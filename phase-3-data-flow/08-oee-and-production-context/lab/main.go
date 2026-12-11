// OEE per shift from a machine event log.
//
//	go run . events.csv
//
// Availability = run time / planned production time
// Performance  = (ideal cycle time x total count) / run time
// Quality      = good count / total count
// OEE          = Availability x Performance x Quality
package main

import (
	"encoding/csv"
	"fmt"
	"log"
	"os"
	"sort"
	"strconv"
	"strings"
	"time"
	_ "time/tzdata" // embed time zone data so LoadLocation works everywhere
)

const (
	idealCycle     = 2 * time.Second // spec sheet: 1 bottle every 2 s = 1800 bottles/hour
	minorStopLimit = 2 * time.Minute // shorter stops count against Performance, not Availability
	productionDay  = "2026-12-10"
	plantZone      = "Asia/Jakarta" // UTC+07:00, no daylight saving
)

// A shift is defined in wall-clock time. End before start means "next day".
type shiftDef struct {
	name       string
	start, end string
	breaks     [][2]string // planned stops: not part of planned production time
	target     int         // bottles the planner expects from this shift
}

var shifts = []shiftDef{
	{"Morning", "06:00", "14:00", [][2]string{{"10:00", "10:30"}}, 11000},
	{"Afternoon", "14:00", "22:00", [][2]string{{"18:00", "18:30"}}, 11000},
	{"Night", "22:00", "06:00", [][2]string{{"02:00", "02:30"}}, 11000},
}

type span struct{ from, to time.Time }

func (s span) dur() time.Duration { return s.to.Sub(s.from) }

// overlap returns how much of a lies inside b.
func overlap(a, b span) time.Duration {
	from, to := a.from, a.to
	if b.from.After(from) {
		from = b.from
	}
	if b.to.Before(to) {
		to = b.to
	}
	if to.After(from) {
		return to.Sub(from)
	}
	return 0
}

type stop struct {
	span
	reason string
}

type counter struct {
	at             time.Time
	total, rejects int
}

func main() {
	if len(os.Args) < 2 {
		log.Fatal("usage: go run . events.csv")
	}
	loc, err := time.LoadLocation(plantZone)
	if err != nil {
		log.Fatal(err)
	}
	stops, counters := load(os.Args[1])

	day, _ := time.ParseInLocation("2006-01-02", productionDay, loc)
	reasonTotals := map[string]time.Duration{}

	fmt.Printf("Production day %s (%s), ideal cycle %v, minor stop < %v\n\n",
		productionDay, plantZone, idealCycle, minorStopLimit)
	fmt.Println("shift      planned  down  run   total  good   target  A      P      Q      OEE    check")

	for _, sd := range shifts {
		win := span{at(day, sd.start), at(day, sd.end)}
		if !win.to.After(win.from) { // e.g. 22:00 -> 06:00 crosses midnight
			win.to = win.to.AddDate(0, 0, 1)
		}
		var breaks []span
		for _, b := range sd.breaks {
			bs := span{at(day, b[0]), at(day, b[1])}
			for bs.from.Before(win.from) { // a 02:00 break of the night shift is tomorrow
				bs.from, bs.to = bs.from.AddDate(0, 0, 1), bs.to.AddDate(0, 0, 1)
			}
			breaks = append(breaks, bs)
		}

		planned := win.dur()
		for _, b := range breaks {
			planned -= b.dur()
		}

		var down time.Duration
		for _, s := range stops {
			in := overlap(s.span, win)
			for _, b := range breaks {
				in -= overlap(s.span, b) // a stop during a planned break is not a loss
			}
			if in <= 0 || s.dur() < minorStopLimit {
				continue // minor stops stay inside run time and lower Performance instead
			}
			down += in
			reasonTotals[s.reason] += in
		}
		run := planned - down

		c0, c1 := counterAt(counters, win.from), counterAt(counters, win.to)
		total := c1.total - c0.total
		good := total - (c1.rejects - c0.rejects)

		a := run.Seconds() / planned.Seconds()
		p := idealCycle.Seconds() * float64(total) / run.Seconds()
		q := float64(good) / float64(total)
		// check: the "simple" formula good x ideal cycle / planned must give the same number
		simple := float64(good) * idealCycle.Seconds() / planned.Seconds()
		fmt.Printf("%-10s %4.0fm  %4.0fm %4.0fm  %5d  %5d  %5d   %5.1f%% %5.1f%% %5.1f%% %5.1f%% %5.1f%%\n",
			sd.name, planned.Minutes(), down.Minutes(), run.Minutes(), total, good, sd.target,
			a*100, p*100, q*100, a*p*q*100, simple*100)
	}

	// Pareto of downtime reasons: biggest loss first, with a running total.
	type rt struct {
		reason string
		d      time.Duration
	}
	var list []rt
	var all time.Duration
	for r, d := range reasonTotals {
		list = append(list, rt{r, d})
		all += d
	}
	sort.Slice(list, func(i, j int) bool { return list[i].d > list[j].d })
	fmt.Println("\nDowntime by reason (Pareto)")
	var cum time.Duration
	for _, x := range list {
		cum += x.d
		bar := strings.Repeat("#", int(x.d.Minutes()/5))
		fmt.Printf("  %-20s %3.0f min  %5.1f%%  cum %5.1f%%  %s\n", x.reason, x.d.Minutes(),
			100*x.d.Seconds()/all.Seconds(), 100*cum.Seconds()/all.Seconds(), bar)
	}
}

func at(day time.Time, hhmm string) time.Time {
	t, err := time.Parse("15:04", hhmm)
	if err != nil {
		log.Fatal(err)
	}
	return time.Date(day.Year(), day.Month(), day.Day(), t.Hour(), t.Minute(), 0, 0, day.Location())
}

// load turns state changes into stop intervals and collects counter snapshots.
func load(path string) ([]stop, []counter) {
	f, err := os.Open(path)
	if err != nil {
		log.Fatal(err)
	}
	defer f.Close()
	r := csv.NewReader(f)
	r.Comment = '#'
	recs, err := r.ReadAll()
	if err != nil {
		log.Fatal(err)
	}
	var stops []stop
	var counters []counter
	var open *stop
	for _, rec := range recs[1:] { // skip header
		ts, err := time.Parse(time.RFC3339, rec[0])
		if err != nil {
			log.Fatal(err)
		}
		switch rec[1] {
		case "counter":
			parts := strings.Split(rec[2], "/")
			total, _ := strconv.Atoi(parts[0])
			rej, _ := strconv.Atoi(parts[1])
			counters = append(counters, counter{ts, total, rej})
		case "state":
			if rec[2] == "STOPPED" && open == nil {
				reason := rec[3]
				if reason == "" {
					reason = "(no reason given)"
				}
				open = &stop{span{from: ts}, reason}
			} else if rec[2] == "RUNNING" && open != nil {
				open.to = ts
				stops = append(stops, *open)
				open = nil
			}
		}
	}
	return stops, counters
}

func counterAt(cs []counter, t time.Time) counter {
	for _, c := range cs {
		if c.at.Equal(t) {
			return c
		}
	}
	log.Fatalf("no counter snapshot at %s", t)
	return counter{}
}
