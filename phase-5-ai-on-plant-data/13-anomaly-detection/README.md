# 13 · Anomaly detection

[← Previous: Portfolio project: Mini Line Monitor](../../project/12-mini-line-monitor/) · [Curriculum](../../README.md) · [Next: Predictive maintenance →](../14-predictive-maintenance/)

A fixed alarm only fires when a value crosses a hard limit, such as "motor above 80 °C". Most problems on a line start long before that. In this lesson you build three days of realistic minute data for the bottle line, hide three faults in it, and find them with plain statistics (mean, standard deviation, z-score, rolling averages) and with an Isolation Forest from scikit-learn. You finish with a table that shows which method catches which fault, how fast, and how many false alarms it costs.

![A bottling line seen from above: hundreds of green bottles on stainless steel conveyors that curve through the hall, driven by orange gear motors mounted on the conveyor frames](images/bottling-line-conveyors.jpg)

*The orange boxes on the conveyor frames are gear motors, one per conveyor section. Each has a temperature that a PLC can read. In this lesson we watch one of them, the conveyor motor of our bottle line, together with how many bottles pass per minute.*

## What you will learn

- [What anomaly detection is](#what-anomaly-detection-is)
- [The data: three days of the bottle line](#the-data-three-days-of-the-bottle-line)
- [Mean, standard deviation and the z-score](#mean-standard-deviation-and-the-z-score)
- [Context: only judge the machine when it runs](#context-only-judge-the-machine-when-it-runs)
- [Rolling averages and the rolling z-score](#rolling-averages-and-the-rolling-z-score)
- [Isolation Forest](#isolation-forest)
- [Comparing the detectors](#comparing-the-detectors)
- [Where this runs in the real system](#where-this-runs-in-the-real-system)
- [Hands-on lab](#hands-on-lab)

## Before you start

- A Linux laptop. No Docker, no PLC.
- **Python 3.10 or newer** with [`uv`](https://docs.astral.sh/uv/) (tested with Python 3.12). `uv run --with ...` downloads the libraries into a throwaway environment, so nothing is installed globally. Versions used: numpy 2.5.5, pandas 3.1.2, scikit-learn 1.10.0.
- Basic Python. If you know JavaScript, a pandas `DataFrame` is close to an array of row objects with fast column operations, and `df["motor_temp_c"]` is one column.
- The register map of the bottle line from [lesson 02](../../phase-1-data-and-protocols/02-modbus-tcp/): bottle count in holding register 0, motor temperature in input register 0 stored as tenths of a degree (452 means 45.2 °C).
- Helpful but not required: [lesson 07](../../phase-3-data-flow/07-time-series-and-reliability/) on time-series tables, because that is where data like this lives.

## What anomaly detection is

An **anomaly** is a reading, or a stretch of readings, that does not look like the machine's normal behaviour. **Anomaly detection** is the job of finding those readings automatically.

It is different from an **alarm limit**. An alarm limit is one fixed number set by the machine builder: "trip the motor above 80 °C". It protects the machine at the last moment. Anomaly detection asks a softer question: "is this unusual for *this* machine, right now?" It can warn while the value is still far below the alarm limit.

Three kinds of anomaly show up again and again on a production line:

| Kind | What it looks like | Bottle-line example |
|---|---|---|
| **Point anomaly** | one reading far from all others | one temperature reading of 53.9 °C between readings of 44 °C (a loose sensor wire) |
| **Drift** | values slowly move away from normal | the motor cooling fan clogs with dust, the temperature climbs 10 °C over two hours |
| **Contextual anomaly** | each value is normal on its own, the combination is not | 48 °C is a normal temperature, 25 bottles per minute is a normal speed while ramping up, but 48 °C *at* 25 bottles per minute means the motor is straining against a jam |

**What happens when it runs.** A detector is a function. It takes the latest readings (and some memory of what normal looked like) and returns a flag: normal or anomaly, often with a score that says how unusual. It runs every time new data arrives, for example once per minute.

**Why factories do this.** Breakdowns are expensive because they are unplanned: the line stops, operators wait, product is scrapped. A warning one hour earlier turns a breakdown into a planned check. Anomaly detection also needs no examples of failures, which matters because a well-run plant has very few.

**Web developer comparison.** It is the same idea as an alert in a monitoring tool that fires when API latency is unusual for this time of day, instead of only when it passes a hard 5-second timeout.

## The data: three days of the bottle line

A real plant would give you data from the [Mini Line Monitor](../../project/12-mini-line-monitor/) database. Here we simulate it, so you know exactly where the faults are and can grade every detector. The generator, [`lab/generate_data.py`](lab/generate_data.py), is seeded, so every run gives the same numbers.

One row per minute, three days, 4320 rows:

| Column | Meaning | Where it would come from |
|---|---|---|
| `ts` | timestamp of the minute | the backend clock |
| `bottles_per_min` | bottles counted in that minute | difference of holding register 0 between two minutes |
| `motor_temp_c` | conveyor motor temperature | input register 0 divided by 10 |
| `event` | ground truth: `none`, `spike`, `jam` or `overheat` | only exists because this is a simulation |

![A PT100 temperature sensor: a thin stainless steel tube about 4 cm long printed "Pt100", with three thin red and black wires coiled behind it, next to a ruler](images/pt100-temperature-sensor.jpg)

*A PT100 sensor, a common way to measure motor and bearing temperature. The steel tip is pushed into the motor housing; its platinum element changes resistance with temperature (100 ohms at 0 °C, hence the name). The three wires go to a PLC input module that converts the resistance into a number, which ends up in input register 0 as 452 for 45.2 °C.*

How the simulated line behaves:

- It runs three shifts (06:00, 14:00, 22:00). Four hours into each shift the line stops for a 30-minute break: 0 bottles per minute.
- Running speed is about 60 bottles per minute with small random variation.
- The motor temperature follows the load with a delay. Each bottle per minute adds a little heat; when the line stops, the motor cools toward the 30 °C room temperature. The delay is a **thermal time constant** of 20 minutes: after a change, the motor covers about 63% of the way to its new temperature in 20 minutes. Afternoons are 1.5 °C warmer than nights.
- The sensor adds ±0.25 °C of noise, and the PLC stores the value in tenths of a degree, so every reading is a multiple of 0.1 °C.

Day 1 is clean. It is our **baseline**: the period we trust to show normal behaviour. Three faults are hidden on days 2 and 3:

| Fault | When | What the data does |
|---|---|---|
| `spike` | day 2, 11:17, one minute | one reading 9 °C too high (loose sensor wire) |
| `jam` | day 2, 15:40–16:05 | speed drops to about 24 bottles/min, the motor strains and heats up |
| `overheat` | day 3, 12:30–14:30, plus the cool-down after | cooling fan clogs: steady temperature rises by up to 10 °C, then the fan is cleaned |

None of these faults ever reaches the 80 °C alarm limit. The highest reading in all three days is 54.8 °C. A fixed alarm would see nothing at all.

## Mean, standard deviation and the z-score

### What they are

The **mean** is the average: add all values, divide by how many there are. It tells you where the centre of normal is.

The **standard deviation** (written **std** or **σ**, the Greek letter sigma) tells you how spread out the values are around the mean. A small std means the values sit close together; a large std means they wander. It is the square root of the average squared distance from the mean.

The **z-score** combines the two. It says how many standard deviations a new value is away from the mean:

```
z = (x − mean) / std
```

A z-score of 0 is exactly average. +2 is two standard deviations above. −3 is three below. Because it is measured in "standard deviations", the same rule works for any signal: temperature in °C, speed in bottles per minute or pressure in bar.

### What happens when it runs

1. Take a stretch of normal data (the baseline) and compute its mean and std once.
2. For every new reading, compute z.
3. If |z| (the size of z, ignoring the sign) is above a limit, flag it. The usual limit is 3.

Why 3? For data shaped like a bell curve (a **normal distribution**), about 99.7% of values fall within ±3 std of the mean. A value outside that band happens about 3 times in 1000 by chance alone. Real plant data is rarely a perfect bell curve, so treat 3 as a starting point that you tune, not a law.

![Animation: a histogram of 1263 day-1 motor temperatures fills up bar by bar; then the mean (44.85 °C) and shaded bands for 1, 2 and 3 standard deviations appear; a new reading of 46.0 °C drops in with z = +1.0, marked normal; then the 11:17 spike of 53.9 °C drops in with z = +7.9, marked anomaly](images/zscore-basics.gif)

*Each bar counts minutes at that temperature on day 1 while the line ran. The green line is the mean, the blue bands are ±1, ±2 and ±3 std. A reading inside the bands is ordinary; the spike lands far to the right of every bar ever seen.*

### On the bottle line

From day 1, while the line runs and the motor is warm, the lab computes:

```
running-only baseline: mean 44.85 C, std 1.14 C -> band 41.4 .. 48.3 C
```

So for a new reading of 53.9 °C:

```
z = (53.9 − 44.85) / 1.14 = +7.9
```

Far outside ±3. Flagged. A reading of 46.0 °C gives z = +1.0: normal.

In pandas this is two lines, because subtracting a number from a column, or dividing a column by a number, works on every row at once:

```python
mu, sigma = normal["motor_temp_c"].mean(), normal["motor_temp_c"].std()
z = (df["motor_temp_c"] - mu) / sigma
flag = z.abs() > 3
```

`Series.std()` in pandas divides by n − 1 by default (the **sample standard deviation**, `ddof=1`). numpy's `np.std` divides by n by default. With a thousand values the difference is tiny, but do not be surprised when the two libraries print slightly different numbers.

### Why factories use it

It is cheap, needs no training data with faults in it, and is easy to explain on the shop floor: "the motor is 7.9 standard deviations hotter than on a normal day". An operator can check that sentence. That matters more than it seems. A detector that nobody trusts gets switched off.

## Context: only judge the machine when it runs

### The problem

The first version in the lab (method A) learns one mean and std from *all* of day 1, breaks included, and flags any minute on days 2 and 3 with |z| > 3:

```
day 1 baseline: mean 44.04 C, std 2.65 C -> band 36.1 .. 52.0 C

== A. fixed z-score, all minutes
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       MISSED
  overheat  caught after  88 min,  39 of 165 minutes flagged
  false alarms: 102 minutes in 8 episodes
```

Two things went wrong. The breaks are in the baseline, so the std is wide (2.65 °C) and the band reaches up to 52 °C: the jam hides inside it, and the overheat is found only after 88 minutes. And every break looks like an anomaly, because the motor cools to about 34 °C, below the band. Those are the 102 minutes of false alarms, in 8 episodes (an **episode** is one run of consecutive flagged minutes, which is what an operator experiences as one alarm).

### The fix

Normal depends on the machine state. A motor that has been stopped for 20 minutes *should* be cool. So the lab adds a column `settled`: true when the line has run without a stop for the last 30 minutes. Method B learns its baseline only from settled minutes and only judges settled minutes:

```python
stopped = df["bottles_per_min"].eq(0)
df["settled"] = stopped.astype(int).rolling(30, min_periods=1).max().eq(0)
```

`rolling(30).max()` looks at the last 30 rows; if any of them was a stop, the max is 1 and the minute is not settled.

```
running-only baseline: mean 44.85 C, std 1.14 C -> band 41.4 .. 48.3 C

== B. fixed z-score, running only
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       caught after  17 min,   3 of  25 minutes flagged
  overheat  caught after  38 min, 110 of 165 minutes flagged
  false alarms: 13 minutes in 3 episodes
```

The band shrank from ±8 °C to ±3.4 °C. All three faults are now caught, the overheat 50 minutes earlier, and false alarms dropped from 102 to 13 minutes.

**Why factories do it this way.** SCADA systems call this **alarm suppression by state** (also "state-based alarming"): an alarm is only active when the machine is in the state where it makes sense. A "motor too cold" alarm during a planned break is noise, and noisy alarms teach operators to ignore all alarms.

**Web developer comparison.** You would not alert on "zero requests per second" for a service during its maintenance window. Same idea.

## Rolling averages and the rolling z-score

### What they are

A **rolling average** (also **moving average**) is the mean of the last N readings, recomputed every time a new reading arrives. A **rolling standard deviation** is the same for the std. Together they give a **rolling z-score**: compare each minute with the last hour, instead of with a fixed day 1.

```python
roll_mean = temp.rolling(60, min_periods=60).mean().shift(1)
roll_std  = temp.rolling(60, min_periods=60).std().shift(1)
z_roll = (temp - roll_mean) / roll_std
```

Step by step:

1. `rolling(60)` makes a window of the current row and the 59 before it. With an integer, the window counts rows, not time; our rows are one minute apart, so 60 rows = 60 minutes. pandas also accepts a time window such as `rolling("60min")` on a time index.
2. `min_periods=60` returns NaN (empty) until there are 60 rows, so the first hour does not produce half-baked numbers.
3. `.shift(1)` moves the result down one row. Now the baseline for minute t is minutes t−60 … t−1. Without it, the current reading would be part of its own baseline and would pull the mean toward itself.
4. The z-score is then computed exactly as before.

### What happens on the bottle line

```
== C. rolling 60 min z-score, running only
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       caught after   5 min,   3 of  25 minutes flagged
  overheat  caught after  10 min,   4 of 165 minutes flagged
  false alarms: 10 minutes in 10 episodes
```

It finds the jam after 5 minutes and the overheat after 10 minutes, much faster than method B. But look at the second number: only 3 of 25 jam minutes and only 4 of 165 overheat minutes are flagged. The animation shows why.

![Animation in two scenes. Scene 1, day 2 15:00 to 16:30: the motor temperature runs flat inside a narrow blue band around the 60-minute rolling mean; at 15:40 the jam starts, the temperature climbs out of the band and three points are flagged red; then the band widens and the flags stop. Scene 2, day 3 12:00 to 15:40: the temperature climbs slowly from 45 to 55 °C; the rolling mean and its band climb with it and only four early points are flagged red; an amber dashed fixed limit at 48.3 °C flags every minute above it in amber until the fan is cleaned and the temperature falls back](images/rolling-zscore.gif)

*Blue line: rolling mean. Blue band: rolling mean ± 3 rolling std. Red dots: rolling z-score flags. Amber dots: the fixed running-only limit of method B. The rolling band chases the data: it catches the moment things change, then accepts the new level as normal.*

A rolling detector compares the present with the recent past. That makes it fast at spotting **change** and blind to a **state** that develops slowly. During the fan fault, the rolling mean lags about half an hour behind the temperature, and the trend inside the window also inflates the rolling std, so z stays around +1.5 to +2.1 while the motor runs at 54 °C. The fixed baseline from day 1 does not move, so it keeps flagging.

**Why factories use both.** A rolling check answers "did something just change?" (a jam, a valve that stuck, a product changeover that went wrong). A fixed baseline answers "is the machine still in its healthy range?" (wear, fouling, a clogged filter). The roadmap suggestion "compare the average of the last few minutes with the average of the last hour" is the same idea as the rolling z-score, with a shorter window for the present.

**Web developer comparison.** A rolling z-score is what anomaly alerts in monitoring tools typically do over a recent window. It is great at catching a deploy that doubled latency, and useless at noticing that latency crept up 2% per week for a year.

## Isolation Forest

### What it is

**Isolation Forest** is a machine-learning algorithm for anomaly detection, published by Fei Tony Liu, Kai Ming Ting and Zhi-Hua Zhou in 2008. Its idea is simple: odd points are easy to separate from the rest.

Imagine every minute as a dot on a chart, with bottles per minute on one axis and motor temperature on the other. Now cut the chart with random straight lines and keep only the side that contains the dot you care about. A dot inside the crowd needs many cuts before it is alone. A dot far from the crowd is alone after one or two cuts. The number of cuts is called the **path length**. Short path length = probably an anomaly.

It is **unsupervised**: you never tell it which minutes were faults. It only needs data that is mostly normal. That suits a factory, which has plenty of normal data and very few recorded failures.

### What happens when it runs

Training (`fit`):

1. Draw a random sample of the training rows (by default 256 rows, or all rows if there are fewer).
2. Build one **isolation tree** from that sample: pick a random feature (a column, here temperature or bottles per minute), pick a random split value between that feature's minimum and maximum in the current group, and split the group in two. Repeat on each half until every point is alone or the tree reaches its depth limit (about log₂ of the sample size, 8 for 256 rows).
3. Repeat steps 1–2 to build many trees: a **forest**. scikit-learn's default is 100 trees; the lab uses 200 for steadier scores.

Scoring a new minute: drop it through every tree, count how many cuts it takes to reach its own leaf, and average over all trees. Few cuts on average means a low score, which means anomaly.

![Animation: about 80 day-1 minutes form a cloud around 60 bottles per minute and 41 to 47 °C; the jam minute (48.2 °C at 25 bottles per minute) sits far to the left. Random blue cuts isolate the jam minute in 2 cuts. Then the same process for an ordinary minute (45.0 °C at 60 bottles per minute) inside the cloud takes 10 cuts. A final card shows averages over 1000 random trees: 1.7 cuts for the jam minute with score_samples −0.723, 9.6 cuts for the ordinary minute with score_samples −0.431](images/isolation-forest.gif)

*The ring marks the minute being isolated. Grey dots are points that the last cut threw away. The jam minute is cut loose almost immediately because nothing else lives near 25 bottles per minute; the ordinary minute keeps sharing its box with neighbours. The cut counts come from the animation script's own trees on an 81-point sample; the scores come from the lab's scikit-learn model.*

### The scikit-learn API, and the sign trap

```python
from sklearn.ensemble import IsolationForest

model = IsolationForest(n_estimators=200, contamination=0.01, random_state=42)
model.fit(normal[["motor_temp_c", "bottles_per_min"]])
```

The parameters that matter (from the [scikit-learn reference](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html), version 1.10.0):

| Parameter | Default | Meaning |
|---|---|---|
| `n_estimators` | 100 | number of trees |
| `max_samples` | `"auto"` | rows drawn per tree; `"auto"` means `min(256, n_samples)` |
| `contamination` | `"auto"` | expected share of outliers in the training data; sets the threshold. A float must be in (0, 0.5] |
| `max_features` | 1.0 | share of features each tree may use |
| `random_state` | None | seed for the random cuts; set it so runs repeat |

Three methods give three related numbers, and their signs confuse everyone the first time:

| Method | Returns | Anomaly looks like |
|---|---|---|
| `score_samples(X)` | the opposite of the paper's anomaly score | **lower** = more abnormal (always negative) |
| `decision_function(X)` | `score_samples(X) - offset_` | **negative** = outlier, positive = inlier |
| `predict(X)` | `-1` or `+1` | **−1** = outlier, +1 = inlier |

`offset_` is the threshold learned during `fit`. With `contamination="auto"` it is fixed at −0.5. With a number such as 0.01, it is set so that about 1% of the training rows fall below it.

Here is the real output for four minutes:

```
offset_ = -0.684  (decision_function = score_samples - offset_)
                motor_temp_c  bottles_per_min  score_samples  decision_function  predict
normal minute           44.8               60         -0.424              0.260        1
jam 16:00               48.2               25         -0.723             -0.039       -1
spike 11:17             53.9               59         -0.575              0.109        1
overheat 14:10          53.3               63         -0.638              0.046        1
```

Read the jam row: score −0.723 is below the threshold −0.684, so the decision function is negative and `predict` says −1. The normal minute is far above the threshold.

### On the bottle line

```
== D. Isolation Forest, running only
  spike     MISSED
  jam       caught after   0 min,  25 of  25 minutes flagged
  overheat  caught after  81 min,   2 of 165 minutes flagged
  false alarms: 20 minutes in 9 episodes
```

The jam, the contextual anomaly, is caught in its first minute and in every one of its 25 minutes. The z-score methods, which only look at temperature, caught 3 of 25.

But the spike and the overheat are missed or nearly missed, even though their temperatures (53.9 and 53.3 °C) are the highest in the whole data set. Why? Look at the table above: those minutes score −0.575 and −0.638, below the normal minute but above the threshold. Two reasons, both worth knowing:

1. **Scores saturate outside the training range.** Day 1 never went above 47.1 °C. To the trees, 53.9 °C and 47.2 °C look the same: both lie beyond the last cut ever made on temperature, in the same leaf. Isolation Forest knows that a point is outside the cloud, not how far outside.
2. **Only half the cuts look at temperature.** With two features, a random cut picks temperature only about half the time. A minute that is odd in temperature but perfectly normal in speed is isolated quickly only by the temperature cuts.

The threshold also matters. With `contamination="auto"` (threshold −0.5) the same model flags all three faults in their first minute, but also 700 normal minutes in 392 episodes: roughly one running minute in three on days 2 and 3. We ran that while writing the lesson; `contamination=0.01` is the trade-off we kept.

**Why factories use it anyway.** It handles many signals at once (temperature, current, speed, pressure, vibration) without you writing a rule for every combination, it needs no fault examples, and it trains in about a quarter of a second on this data (200 trees, 1263 rows, measured on the laptop used for this lesson). It is a good second opinion next to simple per-signal checks, not a replacement for them.

## Comparing the detectors

[`lab/compare.py`](lab/compare.py) puts all methods in one table and adds method E: flag a minute when either B (fixed z-score, running only) or D (Isolation Forest) flags it.

| method | spike | jam | overheat | false alarm minutes | false alarm episodes |
|:--|:--|:--|:--|--:|--:|
| A. fixed z-score, all minutes | 0 min | missed | 88 min | 102 | 8 |
| B. fixed z-score, running only | 0 min | 17 min | 38 min | 13 | 3 |
| C. rolling 60 min z-score, running only | 0 min | 5 min | 10 min | 10 | 10 |
| D. Isolation Forest, running only | missed | 0 min | 81 min | 20 | 9 |
| E. B or D | 0 min | 0 min | 38 min | 21 | 10 |

The times are "minutes from the start of the fault to the first flag". What to take away:

- **Context first.** Moving from A to B (judging only settled, running minutes) was the biggest single improvement, and it needed no machine learning.
- **Each method sees a different kind of fault.** The fixed z-score is best at slow drift, the rolling z-score at sudden change, Isolation Forest at combinations of signals.
- **Combining is cheap.** E catches all three faults, the jam immediately, for 8 extra false-alarm minutes over B.
- **Grade against known events.** You only know these numbers because the data has a ground-truth column. On a real line, build that column from the maintenance log and the operators' downtime reasons (lesson 08), then grade your detector the same way before anyone relies on it.

These results are for one simulated data set with one seed. Change the seed or the fault sizes and the numbers move; the pattern (which method sees which kind of fault) is what carries over.

## Where this runs in the real system

In the [Mini Line Monitor](../../project/12-mini-line-monitor/), readings arrive every second in PostgreSQL. A simple and robust setup:

1. A job runs once per minute (a Go ticker, a cron job, or a Python worker). It reads the last 60 minutes from the database.
2. It computes the per-minute features (bottles per minute, mean temperature, the `settled` flag) and runs the detectors.
3. It writes the result into an `anomalies` table: timestamp, method, score, flagged.
4. The dashboard shows the flags as markers on the trend chart, and a supervisor can mark each one as "real" or "false alarm". Those marks become your ground truth for tuning.

The baseline (mean, std, the trained Isolation Forest) is recomputed on purpose, for example weekly from a period the team agrees was normal, never automatically from the latest data. Otherwise a slowly failing machine teaches the detector that failing is normal, exactly the trap the rolling z-score fell into above.

Keep it **read-only**: an anomaly detector informs people, it does not stop the line or write to the PLC (lesson 11).

## Hands-on lab

All code is in [`lab/`](lab/). Every command below was run while writing this lesson and the outputs are real.

| File | What it is |
|---|---|
| [`generate_data.py`](lab/generate_data.py) | simulates three days of minute data with three hidden faults |
| [`data/line_minute.csv`](lab/data/line_minute.csv) | its output (139 KB), committed so you can open it right away |
| [`common.py`](lab/common.py) | loading, the `settled` column, the day-1 / days-2-3 split, and the grading function |
| [`zscore_detect.py`](lab/zscore_detect.py) | methods A, B and C |
| [`iforest_detect.py`](lab/iforest_detect.py) | method D, Isolation Forest |
| [`compare.py`](lab/compare.py) | the comparison table and method E |

### Step 1: generate the data

```bash
cd phase-5-ai-on-plant-data/13-anomaly-detection/lab
uv run --with numpy --with pandas python generate_data.py
```

Expected output:

```
wrote line_minute.csv: 4320 rows, 139 KB
event
jam           25
none        4129
overheat     165
spike          1
       bottles_per_min  motor_temp_c
count          4320.00       4320.00
mean             56.02         44.21
std              14.85          2.92
min               0.00         31.60
25%              58.00         43.60
50%              60.00         44.50
75%              61.00         45.80
max              66.00         54.80
```

Open `data/line_minute.csv` and find `2026-11-03 11:17:00`. That is the spike: 53.9 °C between readings around 44 °C.

### Step 2: z-score detectors

```bash
uv run --with numpy --with pandas python zscore_detect.py
```

Expected output:

```
day 1 baseline: mean 44.04 C, std 2.65 C -> band 36.1 .. 52.0 C

== A. fixed z-score, all minutes
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       MISSED
  overheat  caught after  88 min,  39 of 165 minutes flagged
  false alarms: 102 minutes in 8 episodes

running-only baseline: mean 44.85 C, std 1.14 C -> band 41.4 .. 48.3 C

== B. fixed z-score, running only
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       caught after  17 min,   3 of  25 minutes flagged
  overheat  caught after  38 min, 110 of 165 minutes flagged
  false alarms: 13 minutes in 3 episodes

== C. rolling 60 min z-score, running only
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       caught after   5 min,   3 of  25 minutes flagged
  overheat  caught after  10 min,   4 of 165 minutes flagged
  false alarms: 10 minutes in 10 episodes

wrote data/zscore_result.csv and data/zscore_summary.csv
```

Try it: change `LIMIT = 3.0` to `2.5` at the top of the script and run again. Watch how many more faulty minutes and how many more false alarms you get.

### Step 3: Isolation Forest

```bash
uv run --with numpy --with pandas --with scikit-learn python iforest_detect.py
```

Expected output:

```
training on 1263 minutes of day 1
offset_ = -0.684  (decision_function = score_samples - offset_)
                motor_temp_c  bottles_per_min  score_samples  decision_function  predict
normal minute           44.8               60         -0.424              0.260        1
jam 16:00               48.2               25         -0.723             -0.039       -1
spike 11:17             53.9               59         -0.575              0.109        1
overheat 14:10          53.3               63         -0.638              0.046        1

== D. Isolation Forest, running only
  spike     MISSED
  jam       caught after   0 min,  25 of  25 minutes flagged
  overheat  caught after  81 min,   2 of 165 minutes flagged
  false alarms: 20 minutes in 9 episodes

wrote data/iforest_result.csv and data/iforest_summary.csv
```

Try it: change `contamination=0.01` to `"auto"`. The jam, spike and overheat are all caught in their first minute, and false alarms jump to 700 minutes.

### Step 4: compare

```bash
uv run --with numpy --with pandas --with tabulate python compare.py
```

Expected output (`tabulate` is only needed to print the Markdown table):

```
== E. B or D (z-score running only, or Isolation Forest)
  spike     caught after   0 min,   1 of   1 minutes flagged
  jam       caught after   0 min,  25 of  25 minutes flagged
  overheat  caught after  38 min, 110 of 165 minutes flagged
  false alarms: 21 minutes in 10 episodes

| method                                                | spike   | jam    | overheat   |   false alarm minutes |   false alarm episodes |
|:------------------------------------------------------|:--------|:-------|:-----------|----------------------:|-----------------------:|
| A. fixed z-score, all minutes                         | 0 min   | missed | 88 min     |                   102 |                      8 |
| B. fixed z-score, running only                        | 0 min   | 17 min | 38 min     |                    13 |                      3 |
| C. rolling 60 min z-score, running only               | 0 min   | 5 min  | 10 min     |                    10 |                     10 |
| D. Isolation Forest, running only                     | missed  | 0 min  | 81 min     |                    20 |                      9 |
| E. B or D (z-score running only, or Isolation Forest) | 0 min   | 0 min  | 38 min     |                    21 |                     10 |
```

### Step 5 (optional): re-render the animations

The GIFs in this lesson are drawn from the CSV files the lab just wrote. From the repository root:

```bash
uv run --with pillow --with pandas python tools/animations/p5_zscore_basics.py
uv run --with pillow --with pandas python tools/animations/p5_rolling_band.py
uv run --with pillow --with pandas --with numpy python tools/animations/p5_isolation_forest.py
```

## Common mistakes

- **The current reading is inside its own baseline.** Without `.shift(1)` after `rolling(...)`, a spike raises the rolling mean and std it is compared against, and its z-score shrinks. Our spike scores z = 3.8 with the shift and only 3.4 without it: one more noisy hour and it would slip under the limit.
- **Training on data that contains the fault.** If day 1 had a clogged fan, the baseline would call a hot motor normal. Pick the baseline period with the maintenance team, and keep it fixed.
- **Judging every minute the same way.** Breaks, start-ups and product changeovers produce "anomalies" that are perfectly normal (method A, 102 false-alarm minutes). Add machine state as context.
- **Reading the Isolation Forest sign backwards.** `predict` returns −1 for outliers and +1 for inliers, and lower `score_samples` means more abnormal. Writing `flag = model.predict(X) == 1` flags every normal minute.
- **`ValueError` about `contamination`.** A float must be in the range (0, 0.5]. Use `"auto"` or a small number such as 0.01.
- **Expecting Isolation Forest to rank "how far out".** Points beyond the training range all get similar scores. If a single signal has a clear healthy range, check it with a z-score as well.
- **`ModuleNotFoundError: No module named 'tabulate'`** from `compare.py`. `DataFrame.to_markdown()` needs the optional `tabulate` package: add `--with tabulate` to the `uv run` command.

## Check your understanding

1. The motor's day-1 running temperatures have mean 44.85 °C and std 1.14 °C. A new reading is 42.0 °C. What is its z-score, and is it flagged with a limit of 3?

   <details><summary>Answer</summary>z = (42.0 − 44.85) / 1.14 = −2.5. |z| = 2.5 is below 3, so it is not flagged. It is cooler than usual, but within the normal spread.</details>

2. Method A (all minutes) produced 102 false-alarm minutes, method B only 13. What changed, and why did it also make method B catch the jam that A missed?

   <details><summary>Answer</summary>B learns its baseline only from settled running minutes and only judges such minutes. Breaks no longer count as anomalies, and because cool break temperatures are no longer in the baseline, the std drops from 2.65 to 1.14 °C. The ±3σ band shrinks from 36.1–52.0 to 41.4–48.3 °C, narrow enough that the jam's 48+ °C crosses it.</details>

3. The fan clog raised the temperature by 10 °C over two hours. Why did the rolling 60-minute z-score flag only 4 of those minutes?

   <details><summary>Answer</summary>The rolling mean follows the slow rise, about half an hour behind, and the rising trend inside the window also makes the rolling std larger. The difference between the reading and its rolling mean stays small compared with the rolling std, so z stays near +2, below the limit of 3. A rolling detector sees change, not a slowly reached bad state.</details>

4. Isolation Forest flagged the jam minute (48.2 °C, 25 bottles/min) but not the overheat minute (53.3 °C, 63 bottles/min), although 53.3 °C is much hotter. Give two reasons.

   <details><summary>Answer</summary>First, the jam is odd in both features at once, while the overheat minute has a perfectly normal speed, and only about half of the random cuts use temperature. Second, all values above the highest training temperature (47.1 °C) fall into the same region of each tree, so the model cannot tell that 53.3 °C is further out than 47.5 °C.</details>

5. Your Isolation Forest returns `decision_function = -0.04` for a minute. What does `predict` return for it, and what does `score_samples` return if `offset_` is −0.684?

   <details><summary>Answer</summary>A negative decision function means outlier, so `predict` returns −1. `score_samples = decision_function + offset_ = −0.04 + (−0.684) = −0.724`.</details>

## Further reading

- [scikit-learn: IsolationForest](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html) — parameters, `offset_`, and the three scoring methods.
- [scikit-learn user guide: novelty and outlier detection](https://scikit-learn.org/stable/modules/outlier_detection.html) — Isolation Forest next to other detectors, with pictures.
- [pandas: DataFrame.rolling](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.rolling.html) — `window`, `min_periods`, `center` and `closed`.
- [pandas user guide: windowing operations](https://pandas.pydata.org/docs/user_guide/window.html) — rolling, expanding and exponentially weighted windows.
- [Isolation forest (Wikipedia)](https://en.wikipedia.org/wiki/Isolation_forest) — the algorithm and the original paper's reference.
- [Standard score (Wikipedia)](https://en.wikipedia.org/wiki/Standard_score) — the z-score, with the bell-curve percentages.
- [Anomaly detection (Wikipedia)](https://en.wikipedia.org/wiki/Anomaly_detection) — the wider field and its vocabulary.
- [Machine Learning roadmap (roadmap.sh)](https://roadmap.sh/machine-learning) — where this lesson sits in a broader ML path.

## Image credits

| File | Source | Author | Licence |
|---|---|---|---|
| `bottling-line-conveyors.jpg` | [Krostitzer Brauerei - Abfuellung.jpg](https://commons.wikimedia.org/wiki/File:Krostitzer_Brauerei_-_Abfuellung.jpg) | ChristianBier | CC BY-SA 3.0 |
| `pt100-temperature-sensor.jpg` | [3 wire PT100 Sensor.jpg](https://commons.wikimedia.org/wiki/File:3_wire_PT100_Sensor.jpg) | Suyash Dwivedi | CC BY-SA 4.0 |

The GIFs are generated by [`tools/animations/p5_zscore_basics.py`](../../tools/animations/p5_zscore_basics.py), [`p5_rolling_band.py`](../../tools/animations/p5_rolling_band.py) and [`p5_isolation_forest.py`](../../tools/animations/p5_isolation_forest.py) from this lesson's lab data, and are released with this repository.
