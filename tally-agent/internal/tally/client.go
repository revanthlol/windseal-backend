package tally

import (
	"bytes"
	"context"
	"encoding/xml"
	"errors"
	"fmt"
	"io"
	"net/http"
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
	resp, err := c.postXML(ctx, buildCompanyAlterIDRequest(c.company))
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
		company = ExtractFirstTagText(resp, "NAME")
	}
	if company == "" {
		return StatusCompanyNotLoaded, "", 0
	}
	return StatusOnline, company, ExtractMaxAlterID(resp)
}

// ExportDeltaVouchers requests vouchers with AlterID > `afterAlterID` via TDL collection filter.
func (c *Client) ExportDeltaVouchers(ctx context.Context, company string, afterAlterID int) (string, int, error) {
	resp, err := c.postXML(ctx, buildDeltaVouchersRequest(company, afterAlterID))
	if err != nil {
		return "", afterAlterID, err
	}
	maxID := ExtractMaxAlterID(resp)
	if maxID < afterAlterID {
		maxID = afterAlterID
	}
	return resp, maxID, nil
}

// ExportMasters fetches all Ledger or StockItem masters from Tally for initial load.
func (c *Client) ExportMasters(ctx context.Context, company, tallyType string) (string, error) {
	return c.postXML(ctx, buildMastersRequest(company, tallyType))
}

// ExportActiveGUIDs fetches all active GUIDs for a Tally collection type.
func (c *Client) ExportActiveGUIDs(ctx context.Context, company, tallyType string) ([]string, error) {
	resp, err := c.postXML(ctx, buildGUIDListRequest(company, tallyType))
	if err != nil {
		return nil, err
	}
	return ExtractGUIDs(resp), nil
}

// scanTagTexts streams XML tokens with constant memory (avoids regex backtracking on huge dumps).
func scanTagTexts(xmlText string, visit func(tag, text string) bool) {
	dec := xml.NewDecoder(strings.NewReader(xmlText))
	dec.Strict = false
	var current string
	var buf strings.Builder
	for {
		tok, err := dec.Token()
		if err != nil {
			return
		}
		switch t := tok.(type) {
		case xml.StartElement:
			current = t.Name.Local
			buf.Reset()
		case xml.CharData:
			if current != "" {
				buf.Write(t)
			}
		case xml.EndElement:
			if current == t.Name.Local {
				text := strings.TrimSpace(buf.String())
				if text != "" && !visit(current, text) {
					return
				}
				current = ""
				buf.Reset()
			}
		}
	}
}

func ExtractFirstTagText(xmlText, tag string) string {
	var found string
	scanTagTexts(xmlText, func(t, text string) bool {
		if t == tag {
			found = text
			return false
		}
		return true
	})
	return found
}

func ExtractGUIDs(xmlText string) []string {
	seen := make(map[string]struct{})
	var out []string
	scanTagTexts(xmlText, func(tag, text string) bool {
		if tag == "GUID" {
			if _, exists := seen[text]; !exists {
				seen[text] = struct{}{}
				out = append(out, text)
			}
		}
		return true
	})
	return out
}

func ExtractMaxAlterID(xmlText string) int {
	maxID := 0
	scanTagTexts(xmlText, func(tag, text string) bool {
		switch tag {
		case "ALTERID", "ALTID", "ALTVCHID", "ALTERVCHID":
			if v, err := strconv.Atoi(text); err == nil && v > maxID {
				maxID = v
			}
		}
		return true
	})
	return maxID
}

func xmlEscape(s string) string {
	var b bytes.Buffer
	_ = xml.EscapeText(&b, []byte(s))
	return b.String()
}

func buildCompanyAlterIDRequest(company string) string {
	companyTag := ""
	if company != "" {
		companyTag = fmt.Sprintf("<SVCURRENTCOMPANY>%s</SVCURRENTCOMPANY>", xmlEscape(company))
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

func buildMastersRequest(company, tallyType string) string {
	return fmt.Sprintf(`<ENVELOPE>
  <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>WindsealMasters</ID></HEADER>
  <BODY><DESC>
    <STATICVARIABLES>
      <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
      <SVCURRENTCOMPANY>%s</SVCURRENTCOMPANY>
    </STATICVARIABLES>
    <TDL><TDLMESSAGE>
      <COLLECTION NAME="WindsealMasters" ISMODIFY="No">
        <TYPE>%s</TYPE>
        <FETCH>GUID,ALTERID,NAME,PARENT,PARTYGSTIN,GSTIN,LEDSTATENAME,STATENAME,EMAIL,LEDGERPHONE,LEDGERMOBILE,ADDRESS,BASEUNITS,HSNCODE,OPENINGBALANCE,OPENINGRATE</FETCH>
      </COLLECTION>
    </TDLMESSAGE></TDL>
  </DESC></BODY>
</ENVELOPE>`, xmlEscape(company), xmlEscape(tallyType))
}

func buildGUIDListRequest(company, tallyType string) string {
	return fmt.Sprintf(`<ENVELOPE>
  <HEADER><VERSION>1</VERSION><TALLYREQUEST>Export</TALLYREQUEST><TYPE>Collection</TYPE><ID>WindsealGUIDList</ID></HEADER>
  <BODY><DESC>
    <STATICVARIABLES>
      <SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>
      <SVCURRENTCOMPANY>%s</SVCURRENTCOMPANY>
    </STATICVARIABLES>
    <TDL><TDLMESSAGE>
      <COLLECTION NAME="WindsealGUIDList" ISMODIFY="No">
        <TYPE>%s</TYPE>
        <NATIVEMETHOD>GUID</NATIVEMETHOD>
      </COLLECTION>
    </TDLMESSAGE></TDL>
  </DESC></BODY>
</ENVELOPE>`, xmlEscape(company), xmlEscape(tallyType))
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
</ENVELOPE>`, xmlEscape(company), afterAlterID)
}
