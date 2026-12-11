# 08 · OEE and production context

[← Previous: Time series and reliability](../07-time-series-and-reliability/) · [Curriculum](../../README.md) · [Next: SCADA and HMI →](../../phase-4-scada-and-standards/09-scada-and-hmi/)

A database full of timestamps and counter values does not answer the question a plant manager asks every morning: "How well did line 1 run yesterday, and what stopped it?" In this lesson you turn the bottle line's raw data into **OEE** (Overall Equipment Effectiveness) per shift, split into its three factors, and rank the reasons the machine stopped. You will write a Go program that computes all of it from an event log, including a night shift that crosses midnight.

![A bottling hall seen from above: long stainless steel conveyors full of brown bottles curve between filling and labelling machines](images/bottling-line-sierra-nevada.jpg)

*A real bottling line. Each machine along the conveyors has its own run state, counters and stops. Look for the small signal towers (stacks of coloured lamps) near the middle: they show whether a machine is running, waiting or stopped. OEE is computed per machine or per line from exactly that kind of information.*

## What you will learn

- [OEE in one picture](#oee-in-one-picture)
- [Availability](#availability)
- [Performance](#performance)
- [Quality](#quality)
- [Downtime reasons](#downtime-reasons)
- [Shifts and production targets](#shifts-and-production-targets)
- [Hands-on lab](#hands-on-lab)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

You should know from the earlier lessons that the filler's PLC exposes:

| Data | Address | Use in OEE |
|---|---|---|
| Coil 0 | conveyor run command | running or stopped, and when it changed |
| Holding register 0 | bottle count | total count |
| Holding registers 1-2 (lesson 02) | lifetime bottle counter, 32 bit | total count that never resets |
| Holding register 1 (lesson 04's map) | reject counter | bottles pushed off the line as bad |

Lesson 07 stored these as time series. Here the input is an **event log**: one row per state change and one counter snapshot per shift boundary, which is what you would extract from the time-series tables.

| Tool | Version |
|---|---|
| Go | 1.27.4 (standard library only) |

## OEE in one picture

**OEE** answers: of the time the line was supposed to make good product, what fraction did it actually spend making good product at full speed? It is the product of three ratios:

```text
OEE = Availability × Performance × Quality
```

Each factor removes one kind of loss. The clearest way to see it is as time:

![Bars showing planned time 450 minutes, run time 402, net run time 361.7 and fully productive time 356.3](images/oee-losses.png)

*Planned production time shrinks three times: by stops (red), by running slower than ideal (amber), and by the time spent making bottles that were rejected (blue). What is left, divided by what you started with, is OEE.*

The formulas, as published on OEE.com:

| Factor | Formula | Loss it measures |
|---|---|---|
| Availability | run time / planned production time | stops |
| Performance | (ideal cycle time × total count) / run time | slow cycles and small stops |
| Quality | good count / total count | rejects |
| OEE | Availability × Performance × Quality | all of them |

If you multiply the three formulas, run time and total count cancel out, which gives a second way to compute the same number:

```text
OEE = (good count × ideal cycle time) / planned production time
```

The lab computes both and prints them side by side as a self-check.

![The morning shift timeline is drawn from 06:00 to 14:00, then the three factor bars fill and OEE appears](images/oee-shift.gif)

*The morning shift from the lab's event log. First the timeline (green running, red stops, amber the 70-second minor stop, grey the meal break), then the three factors, then OEE = 79.2 %.*

## Availability

### What it is

**Availability** is the share of the planned production time in which the machine was actually running.

- **Planned production time** is the shift length minus time when nobody intends to produce, such as scheduled meal breaks. OEE.com puts it as excluding "any Shift Time where there is no intention of running production".
- **Stop time** (or **downtime**) is every stop during planned production time that is long enough to have a reason recorded: breakdowns, jams, missing material, and also planned stops such as **changeovers** (switching the line from one product to another).
- **Run time** = planned production time − stop time.

### What happens step by step

1. Take the shift window, for example 06:00 to 14:00 (480 minutes).
2. Subtract planned breaks: 10:00 to 10:30, leaving 450 minutes of planned production time.
3. Turn the run state history into stop intervals: the machine changed to STOPPED at 07:42 and back to RUNNING at 08:05, so that is a 23-minute stop.
4. Clip each stop to the shift window and remove any part that falls inside a planned break (a stop during lunch is not a loss).
5. Ignore stops shorter than the minor-stop limit (2 minutes in the lab); they are counted under Performance instead.
6. Add up the remaining stops: that is stop time.

### On the bottle line

The morning shift's event log has two real stops and one tiny one:

| From | To | Reason | Counted as |
|---|---|---|---|
| 07:42 | 08:05 | Bottle jam | 23 min stop time |
| 09:12:00 | 09:13:10 | (no reason given) | 70 s minor stop, Performance |
| 10:00 | 10:30 | Meal break | planned, not counted |
| 11:15 | 11:40 | No caps (material) | 25 min stop time |

Stop time 48 minutes, run time 450 − 48 = 402 minutes, Availability = 402 / 450 = **89.3 %**.

![A yellow robot cell with a signal tower showing a lit red lamp above an orange and a green lamp, and a grey push-button box below](images/stack-light-robot-cell.jpg)

*A signal tower (stack light) on a robot cell: red on top, then orange, then green. Here the red lamp is lit, which on most machines means stopped or faulted. The PLC switches these lamps from the same run and fault bits that the OEE software reads; the colour meaning is set by each plant, so check the machine's documentation.*

### Why factories do it this way

Stops are usually the biggest and most visible loss, and they have clear owners: maintenance for breakdowns, logistics for missing material, production planning for changeovers. Measuring them separately from speed and quality tells each team which part of the number is theirs. Counting changeovers as downtime, even though they are planned, keeps pressure on making them shorter (a whole discipline, SMED, exists for that).

### Compared with what you know

Availability is the uptime percentage of a web service, with one twist: the denominator is not 24 hours but the **planned** time. A maintenance window announced in advance is excluded, the way a status page does not count scheduled maintenance as an outage. An unexpected crash, or a deploy that takes the service down, counts.

## Performance

### What it is

**Performance** compares how much the machine made while it was running with how much it could have made at its **ideal cycle time**: the fastest time per unit the machine is designed for, usually from the machine's specification. For the filler it is 2 seconds per bottle (1,800 bottles per hour).

```text
Performance = (ideal cycle time × total count) / run time
```

Two losses lower it:

- **slow cycles**: the machine runs, but slower than ideal (worn parts, an operator turned the speed down);
- **small stops** (minor stops): stops of a few seconds or a minute that nobody records a reason for, such as a bottle tipping over and an operator setting it upright.

### What happens step by step

1. Take the run time from Availability: 402 minutes = 24,120 seconds.
2. Take the total count for the shift: the lifetime counter at 14:00 minus the lifetime counter at 06:00.
3. Multiply total count by ideal cycle time: the time the bottles *should* have taken.
4. Divide by run time.

### On the bottle line

![Two bars: 12,060 bottles possible at ideal speed in 402 minutes, 10,850 actually made](images/performance-bottles.png)

*The grey bar is what the run time allows at 2 s per bottle; the blue bar is what the counter says was made. The gap is the speed loss.*

The counter went from 1,234,567 to 1,245,417: 10,850 bottles. At 2 s per bottle they should have taken 21,700 s. The machine was running for 24,120 s. Performance = 21,700 / 24,120 = **90.0 %**. The missing 2,420 seconds (40.3 minutes) are the 70-second minor stop plus slower cycles spread over the shift; the counter alone cannot tell you which.

Notice that the counter is a lifetime counter read at two moments, not a sum of increments. That is deliberate: if the gateway was offline for a minute, the difference between the two snapshots is still correct (and lesson 07 made sure the snapshots arrive).

### Why factories do it this way

Speed losses are invisible on the floor: the line looks busy. Without this factor a line that runs all shift at 70 % of its rated speed would show perfect availability. Splitting small stops out of Availability by a duration limit is a practical choice: operators cannot be asked to type a reason for every 20-second hiccup, but those hiccups still cost output, and Performance catches them.

### Compared with what you know

Performance is throughput against capacity: a server that can handle 1,800 requests per hour, handled 10,850 in 6.7 hours of uptime, and was therefore working at 90 % of what it could. Small stops are like brief stalls (GC pauses, lock waits) that never trigger an alert but show up as lower throughput.

## Quality

### What it is

**Quality** is the share of good units among all units made:

```text
Quality = good count / total count
```

A **reject** (also called **NG**, "no good") is a unit that does not meet specification: an underfilled bottle, a missing cap, a crooked label. Inspection stations (a weight check, a camera) push rejects off the line, and the PLC counts them in a separate counter. Good count = total count − reject count.

In standard OEE, a unit that is reworked and passes later still counts as a reject here: Quality measures **first-pass** good units.

### What happens step by step

1. Read the reject counter at the start and at the end of the shift, like the total counter.
2. The difference is the reject count for the shift.
3. Good count = total − rejects.
4. Quality = good / total.

### On the bottle line

![Three bars: 10,850 bottles in total, 10,690 good, 160 rejects](images/quality-bottles.png)

*Both numbers come from counter differences over the shift: the lifetime bottle counter and the reject counter.*

The reject counter went from 20,000 to 20,160: 160 rejects. Good count = 10,850 − 160 = 10,690. Quality = 10,690 / 10,850 = **98.5 %**.

In the afternoon shift the motor overheated at 15:30 and the reject count is much higher: 410 rejects, Quality 96.3 %. Looking at OEE factors side by side and next to the downtime reasons is how such links are found.

### Why factories do it this way

A reject costs twice: the material is wasted, and the machine time spent making it is lost. Expressing quality as a share of output (instead of just "160 rejects") puts it on the same scale as the other two factors, so they can be multiplied and compared. In OEE.com's breakdown of the six big losses, process defects and reduced yield (rejects at startup) are the two Quality losses.

### Compared with what you know

Quality is the success rate of requests: 10,850 requests served, 160 returned errors, 98.5 % succeeded. An error that the client retries successfully still counts as an error the first time, just as a reworked bottle does.

## Downtime reasons

### What it is

A stop without a reason is just a red bar. To improve, the plant must know **why** the machine stopped. A **downtime reason** (or **reason code**) is a label attached to each stop, chosen from a fixed list such as:

| Category | Example reasons |
|---|---|
| Breakdown | motor overheat, sensor fault |
| Material | no caps, no bottles, no labels |
| Process | bottle jam, cleaning |
| Planned | changeover, meal break, planned maintenance |

### What happens step by step

1. The machine stops. The PLC's run bit goes from 1 to 0 and the software opens a stop event with a start time.
2. Some reasons can be detected automatically from PLC fault bits (for example a motor overload alarm means "motor overheat").
3. Otherwise the operator panel (the **HMI**, human-machine interface) asks the operator to pick a reason from the list, often only for stops longer than a few minutes.
4. When the run bit goes back to 1, the stop event is closed with its end time and reason.
5. Reports sum the durations per reason and sort them from largest to smallest. Drawn as bars with a running-total line, this is a **Pareto chart**.

### On the bottle line

The lab sums the stops of the whole production day:

![Pareto chart: No caps 55 minutes, Motor overheat 40, Bottle jam 38, Changeover 12, with a running total line reaching 100 percent](images/downtime-pareto.png)

*The tallest bar is the biggest loss. The blue running total shows that the first two reasons already account for about two thirds of all downtime.*

```text
Downtime by reason (Pareto)
  No caps (material)    55 min   37.9%  cum  37.9%  ###########
  Motor overheat        40 min   27.6%  cum  65.5%  ########
  Bottle jam            38 min   26.2%  cum  91.7%  #######
  Changeover            12 min    8.3%  cum 100.0%  ##
```

"No caps" happened twice (morning and night) and is the biggest single cause. That is a logistics problem, not a machine problem, and a good example of why reasons matter: the fix is a better cap supply, not a new filler.

### Why factories do it this way

Improvement time is limited, so it goes to the biggest loss first. A Pareto chart makes that decision obvious, and the reason list turns arguments ("the machine is always broken") into numbers ("material shortages cost 55 minutes yesterday, breakdowns 40"). A good reason list is short (operators will not scroll through 80 codes at 3 a.m.) and has a visible "unknown" bucket, so you can see how much downtime is still unexplained.

### Compared with what you know

This is incident tagging in operations: every outage gets a root-cause category, and the monthly review sorts categories by total minutes of downtime. Pareto charts are the same as sorting error types in an error tracker by number of affected users.

## Shifts and production targets

### What it is

A **shift** is a block of working time with its own crew, for example Morning 06:00-14:00, Afternoon 14:00-22:00 and Night 22:00-06:00. Almost every production report is grouped by shift, because each shift has a supervisor who is responsible for its numbers.

A **production day** is the set of shifts that belong together. In the lab, production day 2026-12-10 starts at 06:00 on December 10 and ends at 06:00 on December 11. The night shift therefore **crosses midnight** but belongs to the day it started.

A **production target** is the number of good units the plan expects from a shift. It usually comes from planned production time, the ideal rate and an expected OEE, or simply from the order book.

### What happens step by step

1. Load the shift calendar (start, end, breaks, target) for the plant's **local time zone**.
2. For a production day, build each shift window. If the end time is earlier than the start time (22:00 to 06:00), the end is on the next calendar day.
3. Build each break window inside its shift; the night shift's 02:00 break is also on the next calendar day.
4. Assign every event to the shift whose window contains it, not to the calendar date of its timestamp.
5. Compute OEE per shift, and compare good count with the target.

![A 24-hour bar from 06:00 to 06:00 with three shifts; after midnight the calendar date changes to Dec 11 but the production day stays Dec 10](images/shift-calendar.gif)

*Follow the cursor past midnight. The red box shows what `GROUP BY date(ts)` would do: it starts putting night-shift readings on December 11. The green box keeps them in production day December 10, where they belong.*

### On the bottle line

The lab's shift calendar lives in code:

```go
var shifts = []shiftDef{
	{"Morning", "06:00", "14:00", [][2]string{{"10:00", "10:30"}}, 11000},
	{"Afternoon", "14:00", "22:00", [][2]string{{"18:00", "18:30"}}, 11000},
	{"Night", "22:00", "06:00", [][2]string{{"02:00", "02:30"}}, 11000},
}
```

and the window logic:

```go
win := span{at(day, sd.start), at(day, sd.end)}
if !win.to.After(win.from) { // e.g. 22:00 -> 06:00 crosses midnight
	win.to = win.to.AddDate(0, 0, 1)
}
```

The night shift's "No caps" stop runs from 23:50 to 00:20. Because the window is 22:00 on Dec 10 to 06:00 on Dec 11, all 30 minutes count against the night shift of production day Dec 10.

Target attainment from the lab results (good count / target of 11,000):

| Shift | Good | Target | Attainment | OEE |
|---|---|---|---|---|
| Morning | 10,690 | 11,000 | 97.2 % | 79.2 % |
| Afternoon | 10,610 | 11,000 | 96.5 % | 78.6 % |
| Night | 11,305 | 11,000 | 102.8 % | 83.7 % |

The target is not the theoretical maximum: 450 minutes at 2 s per bottle is 13,500 bottles. A target of 11,000 assumes an OEE of about 81 %. Meeting the target and having a high OEE are related but different questions.

### Why factories do it this way

Shift is the unit of responsibility: the morning supervisor cannot fix what happened at night, so mixing shifts in one number hides who needs help. Production days that start at 06:00 (or whenever the first shift starts) keep a night shift's work in one report instead of splitting it across two calendar days. Targets per shift give the crew something concrete to aim for during the shift, which is why plants often show "target vs actual" on a big screen next to the line.

### Compared with what you know

- Shifts are time zones for business logic: "which day does this belong to" depends on a rule, not on the UTC date. The same problem appears when a store's sales day ends at 02:00 after closing.
- Store timestamps in UTC (lesson 07), and convert to the plant's time zone only when assigning shifts. The lab uses `time.LoadLocation("Asia/Jakarta")` (UTC+07:00, no daylight saving). In a country with daylight saving time, one night shift per year is an hour longer and one is an hour shorter, and planned production time must follow.
- `GROUP BY date(ts)` is the classic bug; `GROUP BY production_day, shift` with both computed from the shift calendar is the fix. In SQL you would usually keep a `shifts` table with one row per shift instance (start, end, production day) and join readings to it with `ts >= start AND ts < end`.

## Hands-on lab

The lab is one Go program and one CSV file in [`lab/`](lab/):

```text
lab/
  events.csv   one production day of the filler: state changes and counter snapshots
  main.go      OEE per shift and the downtime Pareto
  go.mod
```

### 1. Look at the event log

```bash
cd phase-3-data-flow/08-oee-and-production-context/lab
cat events.csv
```

```text
# Bottle filler event log for production day 2026-12-10 (plant time, UTC+07:00).
# state rows come from coil 0 (conveyor running) plus the reason the operator picked.
# counter rows are snapshots of the PLC's lifetime counters (total bottles, rejects).
ts,kind,value,reason
2026-12-10T06:00:00+07:00,counter,1234567/20000,
2026-12-10T06:00:00+07:00,state,RUNNING,
2026-12-10T07:42:00+07:00,state,STOPPED,Bottle jam
2026-12-10T08:05:00+07:00,state,RUNNING,
2026-12-10T09:12:00+07:00,state,STOPPED,
2026-12-10T09:13:10+07:00,state,RUNNING,
2026-12-10T10:00:00+07:00,state,STOPPED,Meal break
2026-12-10T10:30:00+07:00,state,RUNNING,
2026-12-10T11:15:00+07:00,state,STOPPED,No caps (material)
2026-12-10T11:40:00+07:00,state,RUNNING,
2026-12-10T14:00:00+07:00,counter,1245417/20160,
2026-12-10T15:30:00+07:00,state,STOPPED,Motor overheat
2026-12-10T16:10:00+07:00,state,RUNNING,
2026-12-10T18:00:00+07:00,state,STOPPED,Meal break
2026-12-10T18:30:00+07:00,state,RUNNING,
2026-12-10T20:05:00+07:00,state,STOPPED,Changeover
2026-12-10T20:17:00+07:00,state,RUNNING,
2026-12-10T22:00:00+07:00,counter,1256437/20570,
2026-12-10T23:50:00+07:00,state,STOPPED,No caps (material)
2026-12-11T00:20:00+07:00,state,RUNNING,
2026-12-11T02:00:00+07:00,state,STOPPED,Meal break
2026-12-11T02:30:00+07:00,state,RUNNING,
2026-12-11T04:10:00+07:00,state,STOPPED,Bottle jam
2026-12-11T04:25:00+07:00,state,RUNNING,
2026-12-11T06:00:00+07:00,counter,1267837/20665,
```

This is sample data written for the lesson, shaped like what you would extract from lesson 07's tables: the `running` tag's changes become state rows, and the lifetime counters are read at each shift boundary. The machine is also logged as STOPPED during meal breaks, as a real run bit would be; the program removes those minutes because they are planned breaks.

### 2. Run the calculation

```bash
go run . events.csv
```

```text
Production day 2026-12-10 (Asia/Jakarta), ideal cycle 2s, minor stop < 2m0s

shift      planned  down  run   total  good   target  A      P      Q      OEE    check
Morning     450m    48m  402m  10850  10690  11000    89.3%  90.0%  98.5%  79.2%  79.2%
Afternoon   450m    52m  398m  11020  10610  11000    88.4%  92.3%  96.3%  78.6%  78.6%
Night       450m    45m  405m  11400  11305  11000    90.0%  93.8%  99.2%  83.7%  83.7%

Downtime by reason (Pareto)
  No caps (material)    55 min   37.9%  cum  37.9%  ###########
  Motor overheat        40 min   27.6%  cum  65.5%  ########
  Bottle jam            38 min   26.2%  cum  91.7%  #######
  Changeover            12 min    8.3%  cum 100.0%  ##
```

How to read it:

- `planned` is 450 minutes for every shift: 480 minus a 30-minute break.
- The `OEE` column is A × P × Q; the `check` column is good × ideal cycle / planned. They must always match. If they do not, a factor is wrong.
- The night shift has the best OEE although it had a 30-minute material stop across midnight.
- The afternoon shift has the worst Quality. Its Pareto entry, "Motor overheat", is a lead worth following (lesson 07's motor temperature data would show it).

### 3. Read the important part of the code

The core of `main.go`, for one shift:

```go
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
```

`overlap` returns how much of a stop falls inside a window. Using it for both the shift window and the breaks handles every awkward case with one function: a stop that started in the previous shift, a stop across midnight, a stop that ran into lunch.

### 4. Try it yourself

These variations were not run while writing the lesson; predict the result first.

- Change `minorStopLimit` to 1 minute. The 70-second stop moves from Performance to Availability. Which numbers change, and does OEE change?
- Add a stop `2026-12-10T13:50:00+07:00 STOPPED` / `2026-12-10T14:20:00+07:00 RUNNING` with a reason. How many minutes does each shift get?
- Set the night shift's target to 12,000 and compute the attainment by hand.

## Common mistakes

**Treating a shift that crosses midnight like the others.** Without the "end before start means next day" rule, the night window runs backwards from 22:00 to 06:00 on the same date. This is real output from the lab with that line disabled:

```text
shift      planned  down  run   total  good   target  A      P      Q      OEE    check
Morning     450m    48m  402m  10850  10690  11000    89.3%  90.0%  98.5%  79.2%  79.2%
Afternoon   450m    52m  398m  11020  10610  11000    88.4%  92.3%  96.3%  78.6%  78.6%
Night      -990m     0m -990m  -21870  -21300  11000   100.0%  73.6%  97.4%  71.7%  71.7%
```

Negative minutes and counts, and an OEE of 71.7 % that looks almost believable. Always sanity check: planned time positive, counts positive, every factor between 0 and 100 %.

**A wrong ideal cycle time.** If someone enters 3 seconds per bottle instead of 2 (real output with `idealCycle = 3 * time.Second`):

```text
Morning     450m    48m  402m  10850  10690  11000    89.3% 135.0%  98.5% 118.8% 118.8%
```

Performance above 100 % means the machine made more than its "ideal" allows, which is impossible. The ideal cycle time is wrong, or the counter counts something else (for example two bottles per cycle). Some teams set the ideal cycle time to a comfortable average instead of the true maximum, which keeps Performance below 100 % but hides speed losses.

**Averaging OEE across shifts.** The day's OEE is total good × ideal cycle / total planned time: (10,690 + 10,610 + 11,305) × 2 s / (3 × 450 × 60 s) = 80.5 %. The plain average of 79.2 %, 78.6 % and 83.7 % is also 80.5 %, but only because all three shifts have the same planned time. Add a short Saturday shift with a bad OEE and the plain average gives it as much weight as a full shift, which is wrong. Aggregate the underlying times and counts, then divide.

**Counting planned breaks as downtime, or excluding changeovers.** Breaks reduce planned production time; changeovers are stop time. Getting either backwards moves several points of OEE and makes your numbers incomparable with any other plant.

**Summing counter values instead of differences.** `SUM(bottle_count)` over a shift adds up lifetime counter readings, giving a huge meaningless number. Take the last value minus the first value (and handle a counter reset to zero, for example after a PLC replacement, by detecting a drop).

**Grouping by calendar date.** See the shift calendar animation: after midnight `date(ts)` moves night-shift data into the next day's report.

## Check your understanding

1. A shift is 8 hours with a 30-minute break. The machine stopped for 45 minutes because of a jam and for 20 minutes for a changeover. What is the Availability?

<details><summary>Answer</summary>

Planned production time = 480 − 30 = 450 minutes. Stop time = 45 + 20 = 65 minutes (the changeover counts). Run time = 385 minutes. Availability = 385 / 450 = 85.6 %.

</details>

2. With an ideal cycle time of 2 seconds, the machine ran 400 minutes and made 11,400 bottles. What is the Performance, and what does it tell you?

<details><summary>Answer</summary>

(2 s × 11,400) / (400 × 60 s) = 22,800 / 24,000 = 95 %. While it was running, the machine produced 95 % of what it could at ideal speed; the remaining 5 % (20 minutes' worth) was lost to slow cycles and stops shorter than the minor-stop limit.

</details>

3. Why does the lab use lifetime counter snapshots at shift boundaries instead of counting MQTT `bottle_count` messages?

<details><summary>Answer</summary>

Counting messages breaks as soon as one is lost or duplicated (QoS 0 losses, QoS 1 duplicates, a gateway outage). The difference between two readings of a counter that only goes up is correct no matter how many messages were lost or repeated in between.

</details>

4. A reading has the timestamp 2026-12-11T00:10:00+07:00. Which shift and production day does it belong to in the lab's calendar, and what would `GROUP BY date(ts)` say?

<details><summary>Answer</summary>

Night shift of production day 2026-12-10 (the night shift runs 22:00 Dec 10 to 06:00 Dec 11). `GROUP BY date(ts)` would put it on 2026-12-11, splitting one shift across two days.

</details>

5. The Pareto shows "No caps (material)" as the top reason. Why is that useful to know beyond the OEE number itself?

<details><summary>Answer</summary>

OEE says how much was lost; the reason says who can fix it. Material shortages belong to logistics or the supplier, not maintenance, so the improvement effort goes to the cap supply first. Fixing the top two reasons would remove about two thirds of the day's downtime.

</details>

## Further reading

- [OEE.com: calculating OEE](https://www.oee.com/calculating-oee/) (the formulas and worked example used in this lesson)
- [OEE.com: the six big losses](https://www.oee.com/oee-six-big-losses/)
- [Overall equipment effectiveness (Wikipedia)](https://en.wikipedia.org/wiki/Overall_equipment_effectiveness)
- [Pareto chart (Wikipedia)](https://en.wikipedia.org/wiki/Pareto_chart)
- [Go `time` package: `LoadLocation`, `AddDate`, durations](https://pkg.go.dev/time)
- [PostgreSQL: window functions](https://www.postgresql.org/docs/current/functions-window.html), for turning a `running` time series into stop intervals with `lag()`

## Image credits

Animations and diagrams without a row below are generated by scripts in [`tools/animations/`](../../tools/animations/) (`p3_oee_shift.py`, `p3_oee_losses.py`, `p3_oee_factors.py`, `p3_shift_calendar.py`).

| File | Source | Author | Licence |
|---|---|---|---|
| `bottling-line-sierra-nevada.jpg` | [Sierra Nevada Bottling.jpg](https://commons.wikimedia.org/wiki/File:Sierra_Nevada_Bottling.jpg) | Seth Taylor | CC BY-SA 4.0 |
| `stack-light-robot-cell.jpg` | [Manufacturing equipment 091.jpg](https://commons.wikimedia.org/wiki/File:Manufacturing_equipment_091.jpg) | Mixabest | CC BY-SA 3.0 |
