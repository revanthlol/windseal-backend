package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"os/signal"
	"path/filepath"
	"syscall"
	"time"

	"github.com/windseal/windseal-backend/tally-agent/internal/buffer"
	"github.com/windseal/windseal-backend/tally-agent/internal/config"
	"github.com/windseal/windseal-backend/tally-agent/internal/erp"
	"github.com/windseal/windseal-backend/tally-agent/internal/tally"
)

type agentState struct {
	LastAlterID int `json:"last_alter_id"`
}

func loadState(path string) agentState {
	raw, err := os.ReadFile(path)
	if err != nil {
		return agentState{}
	}
	var st agentState
	_ = json.Unmarshal(raw, &st)
	return st
}

func saveState(path string, st agentState) {
	_ = os.MkdirAll(filepath.Dir(path), 0o750)
	b, _ := json.MarshalIndent(st, "", "  ")
	_ = os.WriteFile(path, b, 0o600)
}

func main() {
	cfgPath := flag.String("config", "config.json", "Path to agent JSON configuration")
	importXMLPath := flag.String("import-xml", "", "Optional: upload one Tally XML export file via enqueue_backfill and exit")
	flag.Parse()

	cfg, err := config.Load(*cfgPath)
	if err != nil {
		log.Fatalf("load config: %v", err)
	}
	store, err := buffer.New(cfg.BufferPath)
	if err != nil {
		log.Fatalf("init buffer: %v", err)
	}

	timeout := time.Duration(cfg.RequestTimeoutSeconds) * time.Second
	tallyClient := tally.NewClient(cfg.TallyURL, cfg.TallyCompany, timeout)
	erpClient := erp.NewClient(cfg.ERPBaseURL, cfg.ERPAPIKey, cfg.ERPAPISecret, timeout)
	state := loadState(cfg.StatePath)

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if *importXMLPath != "" {
		raw, err := os.ReadFile(*importXMLPath)
		if err != nil {
			log.Fatalf("read xml file: %v", err)
		}
		idemKey := fmt.Sprintf("backfill-%s-%d", filepath.Base(*importXMLPath), len(raw))
		if err := erpClient.EnqueueBackfill(ctx, string(raw), cfg.TallyCompany, "", 200, idemKey); err != nil {
			log.Fatalf("enqueue_backfill failed: %v", err)
		}
		log.Printf("queued backfill from %s (%d bytes)", *importXMLPath, len(raw))
		return
	}

	log.Printf("windseal-tally-agent started (tally=%s erp=%s poll=%ds last_alter_id=%d)",
		cfg.TallyURL, cfg.ERPBaseURL, cfg.PollIntervalSeconds, state.LastAlterID)

	ticker := time.NewTicker(time.Duration(cfg.PollIntervalSeconds) * time.Second)
	defer ticker.Stop()

	// Deletes do not increment Tally's AlterID, so diff active GUIDs every 10 minutes.
	reconcileTicker := time.NewTicker(10 * time.Minute)
	defer reconcileTicker.Stop()

	lastCompany := cfg.TallyCompany
	runCycle := func() {
		flushBuffer(ctx, store, erpClient)

		status, company, remoteAlterID := tallyClient.CheckStatus(ctx)
		if company != "" {
			lastCompany = company
		}
		if hb, err := erpClient.Heartbeat(ctx, status, state.LastAlterID, company); err != nil {
			log.Printf("heartbeat failed: %v", err)
		} else if !hb.SyncEnabled {
			return
		} else if hb.LastAlterID > state.LastAlterID {
			state.LastAlterID = hb.LastAlterID
			saveState(cfg.StatePath, state)
		}

		if status != tally.StatusOnline {
			log.Printf("tally status: %s", status)
			return
		}
		if remoteAlterID <= state.LastAlterID {
			return
		}

		xmlPayload, maxID, err := tallyClient.ExportDeltaVouchers(ctx, company, state.LastAlterID)
		if err != nil {
			log.Printf("export delta failed: %v", err)
			return
		}
		delta := buffer.Delta{
			IdempotencyKey: fmt.Sprintf("tally-%s-%d-%d", company, state.LastAlterID, maxID),
			Source:         "Tally Delta",
			EntityType:     "Voucher",
			Company:        company,
			MaxAlterID:     maxID,
			XMLPayload:     xmlPayload,
		}
		if err := store.Append(delta); err != nil {
			log.Printf("buffer append failed: %v", err)
			return
		}
		state.LastAlterID = maxID
		saveState(cfg.StatePath, state)
		flushBuffer(ctx, store, erpClient)
	}

	runCycle()
	for {
		select {
		case <-ctx.Done():
			log.Println("windseal-tally-agent stopping.")
			return
		case <-ticker.C:
			runCycle()
		case <-reconcileTicker.C:
			runGUIDReconcile(ctx, tallyClient, erpClient, lastCompany)
		}
	}
}

func runGUIDReconcile(ctx context.Context, tallyClient *tally.Client, erpClient *erp.Client, company string) {
	if company == "" {
		return
	}
	targets := []struct {
		tallyType string
		doctype   string
	}{
		{"StockItem", "Item"},
		{"Voucher", "Sales Invoice"},
		{"Voucher", "Purchase Invoice"},
	}
	ts := time.Now().UTC().Format("200601021504")
	for _, t := range targets {
		guids, err := tallyClient.ExportActiveGUIDs(ctx, company, t.tallyType)
		if err != nil {
			log.Printf("GUID export failed (%s): %v", t.tallyType, err)
			continue
		}
		idemKey := fmt.Sprintf("guid-rec-%s-%s-%s", company, t.doctype, ts)
		if err := erpClient.ReconcileDeletes(ctx, t.doctype, guids, idemKey); err != nil {
			log.Printf("reconcile_deletes failed (%s): %v", t.doctype, err)
		}
	}
}

func flushBuffer(ctx context.Context, store *buffer.Store, erpClient *erp.Client) {
	items, err := store.ReadAll()
	if err != nil {
		log.Printf("read buffer failed: %v", err)
		return
	}
	if len(items) == 0 {
		return
	}
	var remaining []buffer.Delta
	for i, d := range items {
		if err := erpClient.IngestXML(ctx, d); err != nil {
			log.Printf("deliver delta %s failed (kept in buffer): %v", d.IdempotencyKey, err)
			remaining = append(remaining, items[i:]...)
			break
		}
		log.Printf("delivered delta %s (alter_id=%d)", d.IdempotencyKey, d.MaxAlterID)
	}
	if err := store.Rewrite(remaining); err != nil {
		log.Printf("rewrite buffer failed: %v", err)
	}
}
