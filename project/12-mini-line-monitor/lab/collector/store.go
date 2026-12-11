package main

import (
	"database/sql"
	"time"

	_ "modernc.org/sqlite" // pure Go SQLite driver, registers "sqlite"
)

const schema = `
CREATE TABLE IF NOT EXISTS readings (
  ts            TEXT PRIMARY KEY,   -- UTC, RFC 3339
  running       INTEGER NOT NULL,   -- 1 = conveyor runs
  sensor        INTEGER NOT NULL,
  bottle_count  INTEGER NOT NULL,
  motor_temp_c  REAL    NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
  ts     TEXT NOT NULL,
  kind   TEXT NOT NULL,             -- plc_offline, plc_online, line_stopped, line_started
  detail TEXT NOT NULL DEFAULT ''
);`

type Store struct{ db *sql.DB }

func OpenStore(path string) (*Store, error) {
	db, err := sql.Open("sqlite", path)
	if err != nil {
		return nil, err
	}
	if _, err := db.Exec(schema); err != nil {
		return nil, err
	}
	return &Store{db: db}, nil
}

func (s *Store) Save(r Reading) error {
	_, err := s.db.Exec(`INSERT INTO readings VALUES (?, ?, ?, ?, ?)`,
		r.TS.Format(time.RFC3339Nano), r.Running, r.Sensor, r.BottleCount, r.MotorTempC)
	return err
}

func (s *Store) Event(kind, detail string) error {
	_, err := s.db.Exec(`INSERT INTO events VALUES (?, ?, ?)`,
		time.Now().UTC().Format(time.RFC3339Nano), kind, detail)
	return err
}

func (s *Store) Latest(n int) ([]Reading, error) {
	rows, err := s.db.Query(`SELECT ts, running, sensor, bottle_count, motor_temp_c
	                         FROM readings ORDER BY ts DESC LIMIT ?`, n)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Reading{}
	for rows.Next() {
		var r Reading
		var ts string
		if err := rows.Scan(&ts, &r.Running, &r.Sensor, &r.BottleCount, &r.MotorTempC); err != nil {
			return nil, err
		}
		r.TS, _ = time.Parse(time.RFC3339Nano, ts)
		out = append(out, r)
	}
	return out, rows.Err()
}

type Event struct {
	TS     string `json:"ts"`
	Kind   string `json:"kind"`
	Detail string `json:"detail"`
}

func (s *Store) Events(n int) ([]Event, error) {
	rows, err := s.db.Query(`SELECT ts, kind, detail FROM events ORDER BY ts DESC LIMIT ?`, n)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	out := []Event{}
	for rows.Next() {
		var e Event
		if err := rows.Scan(&e.TS, &e.Kind, &e.Detail); err != nil {
			return nil, err
		}
		out = append(out, e)
	}
	return out, rows.Err()
}
