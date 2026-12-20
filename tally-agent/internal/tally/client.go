package tally

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	StatusOnline           = "Online"
	StatusTallyOffline     = "Tally Offline"
	StatusCompanyNotLoaded = "Company Not Loaded"
	StatusDialogOpen       = "Dialog Open"
)

var (
	alterIDRe = regexp.MustCompile(`<ALT(?:ER)?VCHID>\s*(\d+)\s*</ALT(?:ER)?VCHID>|<ALT(?:ER)?ID>\s*(\d+)\s*</ALT(?:ER)?ID>`)
	companyRe = regexp.MustCompile(`<NAME[^>]*>\s*([^<]+?)\s*</NAME>`)
)

// Client sends strictly sequential XML-over-HTTP requests to Tally (:9000).
// Tally can block on UI dialogs or fail when parallel requests hit it simultaneously.
type Client struct {
	mu      sync.Mutex
	url     string
	company string
	http    *http.Client
}

func NewClient(url, company string, timeout time.Duration) *Client {
	return &Client{
		url:     url,
		company: company,
		http:    &http.Client{Timeout: timeout},
	}
}

func (c *Client) postXML(ctx context.Context, body string) (string, error) {
	c.mu.Lock()
	defer c.mu.Unlock()

	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.url, bytes.NewBufferString(body))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "text/xml; charset=utf-8")

	resp, err := c.http.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		return "", fmt.Errorf("tally HTTP status %d", resp.StatusCode)
	}
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		return "", err
	}
	return string(raw), nil
}

// CheckStatus queries Tally for its active company and latest AlterID.
// Returns (status, detectedCompany, maxAlterID).
func (c *Client) CheckStatus(ctx context.Context) (string, string, int) {
	xmlReq := buildCompanyAlterIDRequest(c.company)
	resp, err := c.postXML(ctx, xmlReq)
	if err != nil {
		if errors.Is(err, context.DeadlineExceeded) {
			return StatusDialogOpen, c.company, 0
		}
		return StatusTallyOffline, c.company, 0
	}
	if strings.Contains(resp, "<LINEERROR>") || !strings.Contains(resp, "<ENVELOPE") {
		return StatusCompanyNotLoaded, c.company, 0
	}
	company := c.company
	if company == "" {
		if m := companyRe.FindStringSubmatch(resp); len(m) > 1 {
			company = strings.TrimSpace(m[1])
		}
	}
	if company == "" {
		return StatusCompanyNotLoaded, "", 0
	}
	return StatusOnline, company, ExtractMaxAlterID(resp)
}

// ExportDeltaVouchers requests vouchers with AlterID > `afterAlterID` via TDL collection filter.
func (c *Client) ExportDeltaVouchers(ctx context.Context, company string, afterAlterID int) (string, int, error) {
	xmlReq := buildDeltaVouchersRequest(company, afterAlterID)
	resp, err := c.postXML(ctx, xmlReq)
	if err != nil {
		return "", afterAlterID, err
	}
	maxID := ExtractMaxAlterID(resp)
	if maxID < afterAlterID {
		maxID = afterAlterID
	}
	return resp, maxID, nil
}

func ExtractMaxAlterID(xmlText string) int {
	maxID := 0
	for _, m := range alterIDRe.FindAllStringSubmatch(xmlText, -1) {
		raw := m[1]
		if raw == "" {
			raw = m[2]
		}
		if v, err := strconv.Atoi(raw); err == nil && v > maxID {
			maxID = v
		}
	}
	return maxID
}

func buildCompanyAlterIDRequest(company string) string {
	companyTag := ""
	if company != "" {
		companyTag = fmt.Sprintf("<SVCURRENTCOMPANY>%s</SVCURRENTCOMPANY>", company)
	}
	return fmt.Sprintf(`<ENVELOPE>
  <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>WindsealCompanyInfo</ID></HEADER>
  <BODY><DESC>
    <STATICVARIABLES><SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>%s</STATICVARIABLES>
    <TDL><TDLMESSAGE>
      <COLLECTION NAME="WindsealCompanyInfo" ISMODIFY="No">
        <TYPE>Company</TYPE>
        <NATIVEMETHOD>Name</NATIVEMETHOD>
        <NATIVEMETHOD>AltMstId</NATIVEMETHOD>
        <NATIVEMETHOD>AltVchId</NATIVEMETHOD>
      </COLLECTION>
    </TDLMESSAGE></TDL>
  </DESC></BODY>
</ENVELOPE>`, companyTag)
}

func buildDeltaVouchersRequest(company string, afterAlterID int) string {
	return fmt.Sprintf(`<ENVELOPE>
  <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>WindsealDeltaVouchers</ID></HEADER>
  <BODY><DESC>
    <STATICVARIABLES>
      <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
      <SVCURRENTCOMPANY>%s</SVCURRENTCOMPANY>
    </STATICVARIABLES>
    <TDL><TDLMESSAGE>
      <COLLECTION NAME="WindsealDeltaVouchers" ISMODIFY="No">
        <TYPE>Voucher</TYPE>
        <FETCH>GUID,ALTERID,VOUCHERTYPENAME,VOUCHERNUMBER,DATE,PARTYLEDGERNAME,NARRATION,REFERENCE,ISCANCELLED,ALLLEDGERENTRIES.LIST,ALLINVENTORYENTRIES.LIST</FETCH>
        <FILTER>WindsealAfterAlterID</FILTER>
      </COLLECTION>
      <SYSTEM TYPE="Formulae" NAME="WindsealAfterAlterID">$AlterId &gt; %d</SYSTEM>
    </TDLMESSAGE></TDL>
  </DESC></BODY>
</ENVELOPE>`, company, afterAlterID)
}
