package config

import (
	"encoding/json"
	"errors"
	"os"
)

type Config struct {
	TallyURL                 string `json:"tally_url"`
	TallyCompany             string `json:"tally_company"`
	ERPBaseURL               string `json:"erp_base_url"`
	ERPAPIKey                string `json:"erp_api_key"`
	ERPAPISecret             string `json:"erp_api_secret"`
	PollIntervalSeconds      int    `json:"poll_interval_seconds"`
	HeartbeatIntervalSeconds int    `json:"heartbeat_interval_seconds"`
	RequestTimeoutSeconds    int    `json:"request_timeout_seconds"`
	BufferPath               string `json:"buffer_path"`
	StatePath                string `json:"state_path"`
}

func Load(path string) (Config, error) {
	raw, err := os.ReadFile(path)
	if err != nil {
		return Config{}, err
	}
	var cfg Config
	if err := json.Unmarshal(raw, &cfg); err != nil {
		return Config{}, err
	}
	if cfg.TallyURL == "" {
		cfg.TallyURL = "http://127.0.0.1:9000"
	}
	if cfg.PollIntervalSeconds < 5 {
		cfg.PollIntervalSeconds = 15
	}
	if cfg.HeartbeatIntervalSeconds < 5 {
		cfg.HeartbeatIntervalSeconds = 15
	}
	if cfg.RequestTimeoutSeconds < 5 {
		cfg.RequestTimeoutSeconds = 20
	}
	if cfg.BufferPath == "" {
		cfg.BufferPath = "./data/delta-buffer.jsonl"
	}
	if cfg.StatePath == "" {
		cfg.StatePath = "./data/agent-state.json"
	}
	if cfg.ERPBaseURL == "" {
		return Config{}, errors.New("erp_base_url is required")
	}
	// Allow env vars to override secrets so keys don't have to sit in config JSON.
	if v := os.Getenv("WINDSEAL_ERP_API_KEY"); v != "" {
		cfg.ERPAPIKey = v
	}
	if v := os.Getenv("WINDSEAL_ERP_API_SECRET"); v != "" {
		cfg.ERPAPISecret = v
	}
	return cfg, nil
}
