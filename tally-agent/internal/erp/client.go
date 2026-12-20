package erp

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strings"
	"time"

	"github.com/windseal/windseal-backend/tally-agent/internal/buffer"
)

// Client talks to windseal_core v1 ingest endpoints over HTTPS with Frappe token auth.
type Client struct {
	baseURL   string
	apiKey    string
	apiSecret string
	http      *http.Client
}

type HeartbeatResponse struct {
	OK                  bool `json:"ok"`
	SyncEnabled         bool `json:"sync_enabled"`
	PollIntervalSeconds int  `json:"poll_interval_seconds"`
	LastAlterID         int  `json:"last_alter_id"`
	WriteBackEnabled    bool `json:"write_back_enabled"`
}

func NewClient(baseURL, apiKey, apiSecret string, timeout time.Duration) *Client {
	return &Client{
		baseURL:   strings.TrimRight(baseURL, "/"),
		apiKey:    apiKey,
		apiSecret: apiSecret,
		http:      &http.Client{Timeout: timeout},
	}
}

func (c *Client) postJSON(ctx context.Context, path string, body any, idempotencyKey string, out any) error {
	raw, err := json.Marshal(body)
	if err != nil {
		return err
	}
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, c.baseURL+path, bytes.NewReader(raw))
	if err != nil {
		return err
	}
	req.Header.Set("Content-Type", "application/json")
	if c.apiKey != "" && c.apiSecret != "" {
		req.Header.Set("Authorization", fmt.Sprintf("token %s:%s", c.apiKey, c.apiSecret))
	}
	if idempotencyKey != "" {
		req.Header.Set("Idempotency-Key", idempotencyKey)
	}
	resp, err := c.http.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	respBody, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}
	if resp.StatusCode >= 300 {
		return fmt.Errorf("ERPNext %s returned %d: %s", path, resp.StatusCode, string(respBody))
	}
	if out != nil {
		var envelope struct {
			Message json.RawMessage `json:"message"`
		}
		if err := json.Unmarshal(respBody, &envelope); err == nil && len(envelope.Message) > 0 {
			return json.Unmarshal(envelope.Message, out)
		}
	}
	return nil
}

func (c *Client) Heartbeat(ctx context.Context, status string, lastAlterID int, company string) (HeartbeatResponse, error) {
	var out HeartbeatResponse
	err := c.postJSON(
		ctx,
		"/api/method/windseal_core.api.v1.ingest.heartbeat",
		map[string]any{
			"status":        status,
			"last_alter_id": lastAlterID,
			"company":       company,
		},
		"",
		&out,
	)
	return out, err
}

func (c *Client) IngestXML(ctx context.Context, d buffer.Delta) error {
	return c.postJSON(
		ctx,
		"/api/method/windseal_core.api.v1.ingest.ingest_xml",
		map[string]any{
			"xml_payload":   d.XMLPayload,
			"source":        d.Source,
			"entity_type":   d.EntityType,
			"tally_company": d.Company,
		},
		d.IdempotencyKey,
		nil,
	)
}

func (c *Client) EnqueueBackfill(ctx context.Context, xmlPayload, company, batchPrefix string, chunkSize int, idempotencyKey string) error {
	return c.postJSON(
		ctx,
		"/api/method/windseal_core.api.v1.ingest.enqueue_backfill",
		map[string]any{
			"xml_payload":   xmlPayload,
			"tally_company": company,
			"batch_prefix":  batchPrefix,
			"chunk_size":    chunkSize,
		},
		idempotencyKey,
		nil,
	)
}

func (c *Client) ReconcileDeletes(ctx context.Context, doctype string, activeGUIDs []string, idempotencyKey string) error {
	return c.postJSON(
		ctx,
		"/api/method/windseal_core.api.v1.ingest.reconcile_deletes",
		map[string]any{
			"doctype":            doctype,
			"active_tally_guids": activeGUIDs,
		},
		idempotencyKey,
		nil,
	)
}
