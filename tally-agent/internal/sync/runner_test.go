package sync

import (
	"context"
	"errors"
	"path/filepath"
	"testing"

	"github.com/windseal/windseal-backend/tally-agent/internal/buffer"
	"github.com/windseal/windseal-backend/tally-agent/internal/erp"
	"github.com/windseal/windseal-backend/tally-agent/internal/tally"
)

type fakeTally struct {
	status     string
	company    string
	alterID    int
	deltaXML   string
	guids      []string
	exportCall int
}

func (f *fakeTally) CheckStatus(context.Context) (string, string, int) {
	return f.status, f.company, f.alterID
}
func (f *fakeTally) ExportDeltaVouchers(context.Context, string, int) (string, int, error) {
	f.exportCall++
	return f.deltaXML, f.alterID, nil
}
func (f *fakeTally) ExportActiveGUIDs(context.Context, string, string) ([]string, error) {
	return f.guids, nil
}

type fakeERP struct {
	syncEnabled bool
	failIngest  bool
	ingested    []buffer.Delta
	reconciled  map[string][]string
}

func (f *fakeERP) Heartbeat(context.Context, string, int, string) (erp.HeartbeatResponse, error) {
	return erp.HeartbeatResponse{OK: true, SyncEnabled: f.syncEnabled}, nil
}
func (f *fakeERP) IngestXML(_ context.Context, d buffer.Delta) error {
	if f.failIngest {
		return errors.New("temporary outage")
	}
	f.ingested = append(f.ingested, d)
	return nil
}
func (f *fakeERP) ReconcileDeletes(_ context.Context, doctype string, guids []string, _ string) error {
	if f.reconciled == nil {
		f.reconciled = map[string][]string{}
	}
	f.reconciled[doctype] = guids
	return nil
}

func TestRunnerBuffersOnOutageThenReplaysAndSkipsWhenPaused(t *testing.T) {
	dir := t.TempDir()
	store, err := buffer.New(filepath.Join(dir, "buf.jsonl"))
	if err != nil {
		t.Fatal(err)
	}
	src := &fakeTally{status: tally.StatusOnline, company: "Windseal", alterID: 50, deltaXML: "<ENVELOPE/>", guids: []string{"g1"}}
	sink := &fakeERP{syncEnabled: true, failIngest: true}
	runner := NewRunner(src, sink, store, filepath.Join(dir, "state.json"), "")

	// ERP down: delta buffered, state advanced so we don't re-export endlessly.
	runner.RunCycle(context.Background())
	if len(sink.ingested) != 0 || runner.State().LastAlterID != 50 {
		t.Fatalf("expected buffered state=50, got ingested=%d state=%d", len(sink.ingested), runner.State().LastAlterID)
	}

	// ERP recovers: buffered delta replayed, no duplicate export needed.
	sink.failIngest = false
	runner.RunCycle(context.Background())
	if len(sink.ingested) != 1 || src.exportCall != 1 {
		t.Fatalf("expected 1 replay and 1 export, got ingested=%d exports=%d", len(sink.ingested), src.exportCall)
	}

	// Paused sync skips new exports.
	sink.syncEnabled = false
	src.alterID = 60
	runner.RunCycle(context.Background())
	if src.exportCall != 1 {
		t.Fatalf("expected paused sync to skip export, got %d", src.exportCall)
	}

	// GUID reconcile forwards active GUIDs.
	runner.RunGUIDReconcile(context.Background())
	if len(sink.reconciled["Item"]) != 1 || len(sink.reconciled["Sales Invoice"]) != 1 {
		t.Fatalf("unexpected reconciled map: %+v", sink.reconciled)
	}
}
