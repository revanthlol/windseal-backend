package erp

import (
	"context"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/windseal/windseal-backend/tally-agent/internal/buffer"
)

func TestHeartbeatAndIngestHeaders(t *testing.T) {
	var gotAuth, gotIdem, gotPath string
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		gotAuth = r.Header.Get("Authorization")
		gotIdem = r.Header.Get("Idempotency-Key")
		gotPath = r.URL.Path
		w.Header().Set("Content-Type", "application/json")
		_, _ = w.Write([]byte(`{"message":{"ok":true,"sync_enabled":true,"poll_interval_seconds":15,"last_alter_id":99,"write_back_enabled":false}}`))
	}))
	defer srv.Close()

	client := NewClient(srv.URL, "k123", "s456", 2*time.Second)
	hb, err := client.Heartbeat(context.Background(), "Online", 50, "Windseal")
	if err != nil {
		t.Fatalf("Heartbeat: %v", err)
	}
	if !hb.OK || hb.LastAlterID != 99 || gotAuth != "token k123:s456" {
		t.Fatalf("unexpected hb=%+v auth=%q", hb, gotAuth)
	}

	err = client.IngestXML(context.Background(), buffer.Delta{
		IdempotencyKey: "tally-delta-1",
		Source:         "Tally Delta",
		EntityType:     "Voucher",
		Company:        "Windseal",
		MaxAlterID:     100,
		XMLPayload:     "<ENVELOPE/>",
	})
	if err != nil {
		t.Fatalf("IngestXML: %v", err)
	}
	if gotIdem != "tally-delta-1" || gotPath != "/api/method/windseal_core.api.v1.ingest.ingest_xml" {
		t.Fatalf("unexpected headers/path: idem=%q path=%q", gotIdem, gotPath)
	}
}
