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

	log.Printf("windseal-tally-agent started (tally=%s erp=%s poll=%ds last_alter_id=%d)",
		cfg.TallyURL, cfg.ERPBaseURL, cfg.PollIntervalSeconds, state.LastAlterID)

	ticker := time.NewTicker(time.Duration(cfg.PollIntervalSeconds) * time.Second)
	defer ticker.Stop()

	runCycle := func() {
		flushBuffer(ctx, store, erpClient)

		status, company, remoteAlterID := tallyClient.CheckStatus(ctx)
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
