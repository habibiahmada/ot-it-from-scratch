// Collector: the smallest working slice of the Mini Line Monitor.
//
// It polls the bottle line over Modbus TCP once per second, stores every
// reading in SQLite, records state changes as events, and serves JSON for a
// dashboard. SQLite stands in for PostgreSQL so it runs without Docker.
//
//	go run . -plc tcp://localhost:5020 -db line.db -http :8080
package main

import (
	"encoding/json"
	"flag"
	"log"
	"net/http"
	"strconv"
	"sync"
	"time"
)

type status struct {
	PLCOnline bool     `json:"plc_online"`
	LastError string   `json:"last_error,omitempty"`
	Latest    *Reading `json:"latest,omitempty"`
}

func main() {
	plcURL := flag.String("plc", "tcp://localhost:5020", "Modbus TCP address of the PLC")
	dbPath := flag.String("db", "line.db", "SQLite file")
	addr := flag.String("http", ":8080", "HTTP listen address")
	flag.Parse()

	store, err := OpenStore(*dbPath)
	if err != nil {
		log.Fatal(err)
	}
	plc, err := NewPLC(*plcURL)
	if err != nil {
		log.Fatal(err)
	}

	var mu sync.Mutex
	st := status{}

	go func() {
		ticker := time.NewTicker(1 * time.Second)
		defer ticker.Stop()
		for range ticker.C {
			r, err := plc.Read()
			mu.Lock()
			wasOnline, prev := st.PLCOnline, st.Latest
			if err != nil {
				st.PLCOnline, st.LastError = false, err.Error()
				mu.Unlock()
				if wasOnline {
					log.Printf("PLC offline: %v", err)
					store.Event("plc_offline", err.Error())
				}
				continue
			}
			st.PLCOnline, st.LastError, st.Latest = true, "", &r
			mu.Unlock()

			if !wasOnline {
				log.Printf("PLC online: count=%d temp=%.1f C", r.BottleCount, r.MotorTempC)
				store.Event("plc_online", "")
			}
			if prev != nil && prev.Running != r.Running {
				kind := map[bool]string{true: "line_started", false: "line_stopped"}[r.Running]
				store.Event(kind, "")
			}
			if err := store.Save(r); err != nil {
				log.Printf("save: %v", err)
			}
		}
	}()

	writeJSON := func(w http.ResponseWriter, v any) {
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(v)
	}
	limit := func(r *http.Request, def int) int {
		if n, err := strconv.Atoi(r.URL.Query().Get("limit")); err == nil && n > 0 && n <= 1000 {
			return n
		}
		return def
	}

	http.HandleFunc("GET /api/status", func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		defer mu.Unlock()
		writeJSON(w, st)
	})
	http.HandleFunc("GET /api/readings", func(w http.ResponseWriter, r *http.Request) {
		rows, err := store.Latest(limit(r, 60))
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, rows)
	})
	http.HandleFunc("GET /api/events", func(w http.ResponseWriter, r *http.Request) {
		rows, err := store.Events(limit(r, 50))
		if err != nil {
			http.Error(w, err.Error(), http.StatusInternalServerError)
			return
		}
		writeJSON(w, rows)
	})

	log.Printf("collector polling %s, API on %s", *plcURL, *addr)
	log.Fatal(http.ListenAndServe(*addr, nil))
}
