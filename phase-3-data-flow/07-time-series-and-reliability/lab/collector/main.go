// collector: store and forward.
//
// Every second it makes one reading of the bottle counter and writes it to a
// local SQLite file FIRST (the outbox). A second loop forwards the oldest
// rows from the outbox to PostgreSQL and deletes them only after Postgres has
// committed them. If Postgres is down, rows simply wait in the outbox.
//
//	go run ./collector
package main

import (
	"context"
	"database/sql"
	"fmt"
	"log"
	"os"
	"os/signal"
	"time"

	"github.com/jackc/pgx/v5"
	_ "modernc.org/sqlite" // pure-Go SQLite driver, registers "sqlite"
)

// DATABASE_URL overrides the default, e.g. for a database on another port.
var pgDSN = envOr("DATABASE_URL", "postgres://postgres@localhost:5432/postgres?sslmode=disable")

func envOr(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

const (
	outboxDSN = "file:buffer.db?_pragma=journal_mode(WAL)&_pragma=busy_timeout(5000)"
	batchSize = 100
)

func main() {
	outbox, err := sql.Open("sqlite", outboxDSN)
	if err != nil {
		log.Fatal(err)
	}
	defer outbox.Close()
	// id gives the order rows were produced in; we always send oldest first.
	_, err = outbox.Exec(`CREATE TABLE IF NOT EXISTS outbox (
		id      INTEGER PRIMARY KEY AUTOINCREMENT,
		ts      TEXT NOT NULL,
		machine TEXT NOT NULL,
		tag     TEXT NOT NULL,
		value   REAL NOT NULL)`)
	if err != nil {
		log.Fatal(err)
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()
	go produce(ctx, outbox)
	time.Sleep(500 * time.Millisecond) // tick half a second after the producer
	forward(ctx, outbox)
}

// produce stands in for the MQTT subscriber of lesson 06: one reading per second.
func produce(ctx context.Context, outbox *sql.DB) {
	count := 120
	for t := range ticker(ctx, time.Second) {
		count++
		ts := t.UTC().Truncate(time.Second).Format(time.RFC3339)
		_, err := outbox.Exec(`INSERT INTO outbox (ts, machine, tag, value) VALUES (?, 'filler', 'bottle_count', ?)`, ts, count)
		if err != nil {
			log.Println("outbox write failed:", err) // the local disk is the last line of defence
		}
	}
}

func forward(ctx context.Context, outbox *sql.DB) {
	var pg *pgx.Conn
	for range ticker(ctx, time.Second) {
		if pg == nil || pg.IsClosed() {
			c, err := connect(ctx)
			if err != nil {
				fmt.Printf("%s postgres DOWN  waiting in outbox: %d\n", now(), pending(outbox))
				continue
			}
			pg = c
			fmt.Printf("%s postgres UP    connected\n", now())
		}
		sent, err := sendBatch(ctx, outbox, pg)
		if err != nil {
			fmt.Printf("%s postgres DOWN  %v\n", now(), short(err))
			pg.Close(context.Background())
			pg = nil
			continue
		}
		if sent > 0 {
			fmt.Printf("%s forwarded %3d rows, left in outbox: %d\n", now(), sent, pending(outbox))
		}
	}
}

func connect(ctx context.Context) (*pgx.Conn, error) {
	cctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	c, err := pgx.Connect(cctx, pgDSN)
	if err != nil {
		return nil, err
	}
	_, err = c.Exec(cctx, `CREATE TABLE IF NOT EXISTS collected (
		ts      timestamptz      NOT NULL,
		machine text             NOT NULL,
		tag     text             NOT NULL,
		value   double precision NOT NULL,
		PRIMARY KEY (machine, tag, ts))`)
	if err != nil {
		c.Close(context.Background())
		return nil, err
	}
	return c, nil
}

// sendBatch copies the oldest rows to Postgres in one transaction, then
// deletes exactly those rows from the outbox.
func sendBatch(ctx context.Context, outbox *sql.DB, pg *pgx.Conn) (int, error) {
	rows, err := outbox.Query(`SELECT id, ts, machine, tag, value FROM outbox ORDER BY id LIMIT ?`, batchSize)
	if err != nil {
		return 0, err
	}
	type row struct {
		id            int64
		ts, mach, tag string
		value         float64
	}
	var batch []row
	for rows.Next() {
		var r row
		if err := rows.Scan(&r.id, &r.ts, &r.mach, &r.tag, &r.value); err != nil {
			rows.Close()
			return 0, err
		}
		batch = append(batch, r)
	}
	rows.Close()
	if len(batch) == 0 {
		return 0, nil
	}

	cctx, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	tx, err := pg.Begin(cctx)
	if err != nil {
		return 0, err
	}
	for _, r := range batch {
		// ON CONFLICT DO NOTHING: if we crash after Postgres commits but before
		// the outbox delete, the replay of the same rows is harmless.
		_, err := tx.Exec(cctx, `INSERT INTO collected (ts, machine, tag, value)
			VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING`, r.ts, r.mach, r.tag, r.value)
		if err != nil {
			tx.Rollback(context.Background())
			return 0, err
		}
	}
	if err := tx.Commit(cctx); err != nil {
		return 0, err
	}
	// Only now is it safe to forget the rows locally.
	_, err = outbox.Exec(`DELETE FROM outbox WHERE id <= ?`, batch[len(batch)-1].id)
	return len(batch), err
}

func pending(outbox *sql.DB) int {
	var n int
	outbox.QueryRow(`SELECT count(*) FROM outbox`).Scan(&n)
	return n
}

func ticker(ctx context.Context, d time.Duration) <-chan time.Time {
	out := make(chan time.Time)
	go func() {
		t := time.NewTicker(d)
		defer t.Stop()
		defer close(out)
		for {
			select {
			case <-ctx.Done():
				return
			case v := <-t.C:
				out <- v
			}
		}
	}()
	return out
}

func now() string { return time.Now().Format("15:04:05") }

func short(err error) string {
	s := err.Error()
	if len(s) > 70 {
		s = s[:70] + "…"
	}
	return s
}
