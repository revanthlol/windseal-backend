package buffer

import (
	"bufio"
	"encoding/json"
	"os"
	"path/filepath"
	"sync"
)

// Delta represents a single buffered Tally XML payload waiting for delivery to ERPNext.
type Delta struct {
	IdempotencyKey string `json:"idempotency_key"`
	Source         string `json:"source"`
	EntityType     string `json:"entity_type"`
	Company        string `json:"company"`
	MaxAlterID     int    `json:"max_alter_id"`
	XMLPayload     string `json:"xml_payload"`
}

// Store is a crash-safe, append-only JSONL local buffer (swap for SQLite later if needed).
type Store struct {
	mu   sync.Mutex
	path string
}

func New(path string) (*Store, error) {
	if err := os.MkdirAll(filepath.Dir(path), 0o750); err != nil {
		return nil, err
	}
	return &Store{path: path}, nil
}

func (s *Store) Append(d Delta) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	f, err := os.OpenFile(s.path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	defer f.Close()

	b, err := json.Marshal(d)
	if err != nil {
		return err
	}
	if _, err := f.Write(append(b, '\n')); err != nil {
		return err
	}
	return f.Sync()
}

func (s *Store) ReadAll() ([]Delta, error) {
	s.mu.Lock()
	defer s.mu.Unlock()

	f, err := os.Open(s.path)
	if os.IsNotExist(err) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	defer f.Close()

	var out []Delta
	scanner := bufio.NewScanner(f)
	// Allow large Tally XML voucher batches (up to 32 MB per line).
	scanner.Buffer(make([]byte, 64*1024), 32*1024*1024)
	for scanner.Scan() {
		line := scanner.Bytes()
		if len(line) == 0 {
			continue
		}
		var d Delta
		if err := json.Unmarshal(line, &d); err != nil {
			return nil, err
		}
		out = append(out, d)
	}
	return out, scanner.Err()
}

func (s *Store) Rewrite(remaining []Delta) error {
	s.mu.Lock()
	defer s.mu.Unlock()

	tmp := s.path + ".tmp"
	f, err := os.OpenFile(tmp, os.O_CREATE|os.O_TRUNC|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	for _, d := range remaining {
		b, err := json.Marshal(d)
		if err != nil {
			f.Close()
			return err
		}
		if _, err := f.Write(append(b, '\n')); err != nil {
			f.Close()
			return err
		}
	}
	if err := f.Sync(); err != nil {
		f.Close()
		return err
	}
	if err := f.Close(); err != nil {
		return err
	}
	return os.Rename(tmp, s.path)
}
