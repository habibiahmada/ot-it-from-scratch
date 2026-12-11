// runsql: a tiny stand-in for psql. It runs every statement in a .sql file
// and prints the rows of each SELECT as a table.
//
//	go run ./runsql schema.sql
package main

import (
	"context"
	"database/sql/driver"
	"fmt"
	"log"
	"os"
	"strings"
	"text/tabwriter"
	"time"

	"github.com/jackc/pgx/v5"
)

// DATABASE_URL overrides the default, e.g. for a database on another port.
var dsn = envOr("DATABASE_URL", "postgres://postgres@localhost:5432/postgres?sslmode=disable")

func envOr(key, def string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return def
}

func main() {
	if len(os.Args) < 2 {
		log.Fatal("usage: runsql file.sql")
	}
	src, err := os.ReadFile(os.Args[1])
	if err != nil {
		log.Fatal(err)
	}
	ctx := context.Background()
	conn, err := pgx.Connect(ctx, dsn)
	if err != nil {
		log.Fatal(err)
	}
	defer conn.Close(ctx)

	for _, stmt := range splitSQL(string(src)) {
		fmt.Println("\n>", firstLine(stmt))
		start := time.Now()
		rows, err := conn.Query(ctx, stmt, pgx.QueryExecModeSimpleProtocol)
		if err != nil {
			log.Fatal(err)
		}
		tw := tabwriter.NewWriter(os.Stdout, 0, 0, 2, ' ', 0)
		names := []string{}
		for _, f := range rows.FieldDescriptions() {
			names = append(names, f.Name)
		}
		if len(names) > 0 {
			fmt.Fprintln(tw, strings.Join(names, "\t"))
		}
		n := 0
		for rows.Next() {
			vals, _ := rows.Values()
			cells := make([]string, len(vals))
			for i, v := range vals {
				cells[i] = format(v)
			}
			fmt.Fprintln(tw, strings.Join(cells, "\t"))
			n++
		}
		tw.Flush()
		if err := rows.Err(); err != nil {
			log.Fatal(err)
		}
		tag := rows.CommandTag().String()
		fmt.Printf("(%s, %d rows shown, %d ms)\n", tag, n, time.Since(start).Milliseconds())
	}
}

func format(v any) string {
	switch x := v.(type) {
	case nil:
		return "NULL"
	case time.Time:
		return x.UTC().Format("2006-01-02 15:04:05")
	case float64:
		return fmt.Sprintf("%.2f", x)
	case float32:
		return fmt.Sprintf("%.2f", x)
	case driver.Valuer: // e.g. NUMERIC
		dv, _ := x.Value()
		return fmt.Sprint(dv)
	default:
		return fmt.Sprint(x)
	}
}

// splitSQL splits on ";" at the end of a line and drops comment-only chunks.
func splitSQL(s string) []string {
	var out []string
	var cur strings.Builder
	for _, line := range strings.Split(s, "\n") {
		cur.WriteString(line + "\n")
		if strings.HasSuffix(strings.TrimSpace(line), ";") {
			if stmt := strings.TrimSpace(cur.String()); hasCode(stmt) {
				out = append(out, stmt)
			}
			cur.Reset()
		}
	}
	return out
}

func hasCode(stmt string) bool {
	for _, l := range strings.Split(stmt, "\n") {
		if t := strings.TrimSpace(l); t != "" && !strings.HasPrefix(t, "--") {
			return true
		}
	}
	return false
}

func firstLine(stmt string) string {
	for _, l := range strings.Split(stmt, "\n") {
		if t := strings.TrimSpace(l); t != "" && !strings.HasPrefix(t, "--") {
			return t
		}
	}
	return ""
}
