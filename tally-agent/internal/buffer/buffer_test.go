package buffer

import (
	"path/filepath"
	"testing"
)

func TestBufferAppendReadRewrite(t *testing.T) {
	path := filepath.Join(t.TempDir(), "delta.jsonl")
	store, err := New(path)
	if err != nil {
		t.Fatalf("New: %v", err)
	}
	d1 := Delta{IdempotencyKey: "k1", MaxAlterID: 10, XMLPayload: "<ENVELOPE/>"}
	d2 := Delta{IdempotencyKey: "k2", MaxAlterID: 11, XMLPayload: "<ENVELOPE/>"}
	if err := store.Append(d1); err != nil {
		t.Fatalf("Append d1: %v", err)
	}
	if err := store.Append(d2); err != nil {
		t.Fatalf("Append d2: %v", err)
	}
	items, err := store.ReadAll()
	if err != nil || len(items) != 2 {
		t.Fatalf("expected 2 items, got %d (err=%v)", len(items), err)
	}
	if err := store.Rewrite(items[1:]); err != nil {
		t.Fatalf("Rewrite: %v", err)
	}
	items, err = store.ReadAll()
	if err != nil || len(items) != 1 || items[0].IdempotencyKey != "k2" {
		t.Fatalf("unexpected remaining items: %+v (err=%v)", items, err)
	}
}
