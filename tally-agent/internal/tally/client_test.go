package tally

import (
	"context"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestExtractMaxAlterID(t *testing.T) {
	xml := `<ENVELOPE><DATA><VOUCHER><ALTERID>42</ALTERID></VOUCHER><ALTVCHID>87</ALTVCHID></DATA></ENVELOPE>`
	if got := ExtractMaxAlterID(xml); got != 87 {
		t.Fatalf("expected 87, got %d", got)
	}
}

func TestExtractGUIDsDeduplicates(t *testing.T) {
	xml := `<ENVELOPE><DATA><GUID>g-1</GUID><GUID> g-2 </GUID><GUID>g-1</GUID><GUID></GUID></DATA></ENVELOPE>`
	got := ExtractGUIDs(xml)
	if len(got) != 2 || got[0] != "g-1" || got[1] != "g-2" {
		t.Fatalf("unexpected GUIDs: %v", got)
	}
}

func TestBuildRequestsEscapeSpecialXMLCharacters(t *testing.T) {
	req := buildDeltaVouchersRequest(`Windseal & Co. <Pvt>`, 10)
	if !strings.Contains(req, `Windseal &amp; Co. &lt;Pvt&gt;`) {
		t.Fatalf("company name was not XML-escaped in request: %s", req)
	}
}

func TestCheckStatusOnlineAndOffline(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte(`<ENVELOPE><NAME>Windseal Test</NAME><ALTVCHID>120</ALTVCHID></ENVELOPE>`))
	}))
	defer srv.Close()

	c := NewClient(srv.URL, "", 2*time.Second)
	status, company, alterID := c.CheckStatus(context.Background())
	if status != StatusOnline || company != "Windseal Test" || alterID != 120 {
		t.Fatalf("unexpected status=%q company=%q alterID=%d", status, company, alterID)
	}

	offline := NewClient("http://127.0.0.1:1", "", 500*time.Millisecond)
	status, _, _ = offline.CheckStatus(context.Background())
	if status != StatusTallyOffline {
		t.Fatalf("expected %q, got %q", StatusTallyOffline, status)
	}
}
