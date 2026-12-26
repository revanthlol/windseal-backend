package main

import (
	"context"
	"crypto/sha256"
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
	agentsync "github.com/windseal/windseal-backend/tally-agent/internal/sync"
	"github.com/windseal/windseal-backend/tally-agent/internal/tally"
)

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

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if *importXMLPath != "" {
		raw, err := os.ReadFile(*importXMLPath)
		if err != nil {
			log.Fatalf("read xml file: %v", err)
		}
		sum := sha256.Sum256(raw)
		idemKey := fmt.Sprintf("backfill-%s-%x", filepath.Base(*importXMLPath), sum[:8])
		if err := erpClient.EnqueueBackfill(ctx, string(raw), cfg.TallyCompany, "", 200, idemKey); err != nil {
			log.Fatalf("enqueue_backfill failed: %v", err)
		}
		log.Printf("queued backfill from %s (%d bytes)", *importXMLPath, len(raw))
		return
	}

	runner := agentsync.NewRunner(tallyClient, erpClient, store, cfg.StatePath, cfg.TallyCompany)
	log.Printf("windseal-tally-agent started (tally=%s erp=%s poll=%ds last_alter_id=%d)",
		cfg.TallyURL, cfg.ERPBaseURL, cfg.PollIntervalSeconds, runner.State().LastAlterID)

	ticker := time.NewTicker(time.Duration(cfg.PollIntervalSeconds) * time.Second)
	defer ticker.Stop()
	reconcileTicker := time.NewTicker(10 * time.Minute)
	defer reconcileTicker.Stop()

	runner.RunCycle(ctx)
	for {
		select {
		case <-ctx.Done():
			log.Println("windseal-tally-agent stopping.")
			return
		case <-ticker.C:
			runner.RunCycle(ctx)
		case <-reconcileTicker.C:
			runner.RunGUIDReconcile(ctx)
		}
	}
}
