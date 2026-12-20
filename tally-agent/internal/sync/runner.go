// Package sync provides the deep Runner module coordinating Tally polling,
// crash-safe delta buffering, ERP delivery, heartbeat syncing, and GUID deletion diffs.
package sync

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"time"

	"github.com/windseal/windseal-backend/tally-agent/internal/buffer"
	"github.com/windseal/windseal-backend/tally-agent/internal/erp"
	"github.com/windseal/windseal-backend/tally-agent/internal/tally"
)

// TallySource is satisfied by tally.Client in production and fakes in tests.
type TallySource interface {
	CheckStatus(ctx context.Context) (status, company string, maxAlterID int)
	ExportDeltaVouchers(ctx context.Context, company string, afterAlterID int) (xml string, maxAlterID int, err error)
	ExportActiveGUIDs(ctx context.Context, company, tallyType string) ([]string, error)
}

// ERPSink is satisfied by erp.Client in production and fakes in tests.
type ERPSink interface {
	Heartbeat(ctx context.Context, status string, lastAlterID int, company string) (erp.HeartbeatResponse, error)
	IngestXML(ctx context.Context, d buffer.Delta) error
	ReconcileDeletes(ctx context.Context, doctype string, activeGUIDs []string, idempotencyKey string) error
}

type State struct {
	LastAlterID int `json:"last_alter_id"`
}

type Runner struct {
	tally       TallySource
	erp         ERPSink
	store       *buffer.Store
	statePath   string
	state       State
	lastCompany string
}

func NewRunner(tallySrc TallySource, erpSink ERPSink, store *buffer.Store, statePath, initialCompany string) *Runner {
	return &Runner{
		tally:       tallySrc,
		erp:         erpSink,
		store:       store,
		statePath:   statePath,
		state:       loadState(statePath),
		lastCompany: initialCompany,
	}
}

func (r *Runner) State() State { return r.state }

func (r *Runner) RunCycle(ctx context.Context) {
	r.FlushBuffer(ctx)

	status, company, remoteAlterID := r.tally.CheckStatus(ctx)
	if company != "" {
		r.lastCompany = company
	}
	if hb, err := r.erp.Heartbeat(ctx, status, r.state.LastAlterID, company); err != nil {
		log.Printf("heartbeat failed: %v", err)
	} else {
		if hb.LastAlterID > r.state.LastAlterID {
			r.state.LastAlterID = hb.LastAlterID
			saveState(r.statePath, r.state)
		}
		if !hb.SyncEnabled {
			return
		}
	}

	if status != tally.StatusOnline || remoteAlterID <= r.state.LastAlterID {
		return
	}

	xmlPayload, maxID, err := r.tally.ExportDeltaVouchers(ctx, company, r.state.LastAlterID)
	if err != nil {
		log.Printf("export delta failed: %v", err)
		return
	}
	if xmlPayload == "" || maxID <= r.state.LastAlterID {
		return
	}
	delta := buffer.Delta{
		IdempotencyKey: fmt.Sprintf("tally-%s-%d-%d", company, r.state.LastAlterID, maxID),
		Source:         "Tally Delta",
		EntityType:     "Voucher",
		Company:        company,
		MaxAlterID:     maxID,
		XMLPayload:     xmlPayload,
	}
	if err := r.store.Append(delta); err != nil {
		log.Printf("buffer append failed: %v", err)
		return
	}
	r.state.LastAlterID = maxID
	saveState(r.statePath, r.state)
	r.FlushBuffer(ctx)
}

func (r *Runner) FlushBuffer(ctx context.Context) {
	items, err := r.store.ReadAll()
	if err != nil || len(items) == 0 {
		return
	}
	var remaining []buffer.Delta
	for i, d := range items {
		if err := r.erp.IngestXML(ctx, d); err != nil {
			log.Printf("deliver delta %s failed (buffered): %v", d.IdempotencyKey, err)
			remaining = append(remaining, items[i:]...)
			break
		}
		log.Printf("delivered delta %s (alter_id=%d)", d.IdempotencyKey, d.MaxAlterID)
	}
	if err := r.store.Rewrite(remaining); err != nil {
		log.Printf("rewrite buffer failed: %v", err)
	}
}

func (r *Runner) RunGUIDReconcile(ctx context.Context) {
	if r.lastCompany == "" {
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
		guids, err := r.tally.ExportActiveGUIDs(ctx, r.lastCompany, t.tallyType)
		if err != nil {
			log.Printf("GUID export failed (%s): %v", t.tallyType, err)
			continue
		}
		idemKey := fmt.Sprintf("guid-rec-%s-%s-%s", r.lastCompany, t.doctype, ts)
		if err := r.erp.ReconcileDeletes(ctx, t.doctype, guids, idemKey); err != nil {
			log.Printf("reconcile_deletes failed (%s): %v", t.doctype, err)
		}
	}
}

func loadState(path string) State {
	raw, err := os.ReadFile(path)
	if err != nil {
		return State{}
	}
	var st State
	_ = json.Unmarshal(raw, &st)
	return st
}

func saveState(path string, st State) {
	_ = os.MkdirAll(filepath.Dir(path), 0o750)
	b, _ := json.MarshalIndent(st, "", "  ")
	_ = os.WriteFile(path, b, 0o600)
}
