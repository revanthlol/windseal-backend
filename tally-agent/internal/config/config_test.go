package config

import (
	"os"
	"path/filepath"
	"testing"
)

func TestLoadAppliesDefaultsAndEnvOverrides(t *testing.T) {
	p := filepath.Join(t.TempDir(), "config.json")
	if err := os.WriteFile(p, []byte(`{"erp_base_url":"https://erp.test"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	t.Setenv("WINDSEAL_ERP_API_KEY", "env-key")
	t.Setenv("WINDSEAL_ERP_API_SECRET", "env-secret")

	cfg, err := Load(p)
	if err != nil {
		t.Fatalf("Load: %v", err)
	}
	if cfg.TallyURL != "http://127.0.0.1:9000" {
		t.Fatalf("unexpected default tally_url: %q", cfg.TallyURL)
	}
	if cfg.PollIntervalSeconds != 15 {
		t.Fatalf("expected default poll interval 15, got %d", cfg.PollIntervalSeconds)
	}
	if cfg.ERPAPIKey != "env-key" || cfg.ERPAPISecret != "env-secret" {
		t.Fatalf("env overrides not applied: key=%q", cfg.ERPAPIKey)
	}
}

func TestLoadRequiresERPBaseURL(t *testing.T) {
	p := filepath.Join(t.TempDir(), "bad.json")
	_ = os.WriteFile(p, []byte(`{"tally_url":"http://127.0.0.1:9000"}`), 0o600)
	if _, err := Load(p); err == nil {
		t.Fatal("expected error when erp_base_url missing")
	}
}
