# 14 · Predictive maintenance

[← Previous: Anomaly detection](../13-anomaly-detection/) · [Curriculum](../../README.md) · [Next: Computer vision for quality control →](../15-computer-vision-qc/)

Machines rarely fail out of nowhere. A worn bearing announces itself weeks ahead with a little more vibration and a little more heat every day. In this lesson you turn 200 days of noisy hourly sensor data from the conveyor motor bearing into a clear degradation trend, extend that trend to a replacement limit to estimate the **remaining useful life** (RUL) in days, and turn the estimate into a work order early enough to get the spare part. Everything runs in Python with pandas and numpy.

![A single deep-groove ball bearing standing on a rock: a steel outer ring and inner ring with a row of polished steel balls between them, held apart by a pressed steel cage; the outer ring is stamped 6203](images/ball-bearing-6203.jpg)

*A 6203 ball bearing, a common size in small electric motors. The shaft goes through the inner ring; the balls roll between the two rings. When the rolling surfaces start to pit and flake, every ball that rolls over the damaged spot gives a small knock. Those knocks are the vibration we will measure.*

## What you will learn

- [What predictive maintenance is](#what-predictive-maintenance-is)
- [How a bearing wears out, and how we measure it](#how-a-bearing-wears-out-and-how-we-measure-it)
- [The data: 200 days of the conveyor motor bearing](#the-data-200-days-of-the-conveyor-motor-bearing)
- [Degradation trends: from noisy readings to a slope](#degradation-trends-from-noisy-readings-to-a-slope)
- [Remaining useful life: extend the trend to the limit](#remaining-useful-life-extend-the-trend-to-the-limit)
- [From RUL to a work order](#from-rul-to-a-work-order)
- [What real systems add](#what-real-systems-add)
- [Hands-on lab](#hands-on-lab)

## Before you start

- A Linux laptop. No Docker, no PLC.
- **Python 3.10 or newer** with [`uv`](https://docs.astral.sh/uv/) (tested with Python 3.12). Versions used: numpy 2.5.5, pandas 3.1.2.
- [Lesson 13](../13-anomaly-detection/) for mean, standard deviation and rolling averages. This lesson reuses them.
- Helpful: [lesson 07](../../phase-3-data-flow/07-time-series-and-reliability/) on downsampling time-series, because "one value per day" is exactly a downsample.

## What predictive maintenance is

**Maintenance** is the work that keeps a machine running: lubricating, adjusting, replacing worn parts. Plants choose *when* to do it in one of three ways:

| Strategy | Rule | Price |
|---|---|---|
| **Reactive** (run to failure) | fix it when it breaks | unplanned stops, damage to other parts, overtime, scrapped product |
| **Preventive** (time-based) | replace every N days or N operating hours, whatever its condition | healthy parts thrown away; a part that wears faster than average still fails between swaps |
| **Predictive** (condition-based) | measure the part's condition and replace it shortly before it would fail | sensors, data, and the skill to read them (this lesson) |

![Animation in three rows, each showing the same bearing vibration curve over 200 days. Reactive: the curve rises until it hits the red limit at day 178 and is marked breakdown. Preventive: the bearing is swapped on day 120 while the curve is still flat, wasting 58 days of life. Predictive: the bearing is swapped in a planned stop on day 168, ten days before the limit](images/maintenance-strategies.gif)

*Same bearing, same vibration history, three decisions. Blue: the old bearing. Green: the new one after the swap. The predictive swap day (168) comes from this lesson's lab: a work order on day 154 plus 14 days to get the part. The 120-day preventive interval is an example value.*

**Predictive maintenance** (often shortened to **PdM**) needs two things: a measurement that changes as the part wears, and a way to project that change forward in time. The first part is called **condition monitoring**; the second is **prognostics**, and its main output is the remaining useful life.

**Why factories do it.** A bearing costs little. A conveyor that stops in the middle of a shift costs a lot: every minute of the whole line is lost, not just the bearing. Predictive maintenance turns that unplanned stop into a 30-minute planned swap during a break, with the spare part already on the shelf.

**Web developer comparison.** It is disk-space monitoring. You do not wait for the disk to be full (reactive), and you do not buy a new disk every month (preventive). You plot usage, fit a line, and say "full in 12 days", then act before that.

## How a bearing wears out, and how we measure it

### What happens inside

A **rolling-element bearing** (ball or roller bearing) carries a rotating shaft. Under load, the metal surfaces of the rings and balls are stressed millions of times. Eventually a tiny crack starts below the surface. It grows, and a flake of metal breaks out. This is called **spalling**. Each time a ball rolls over the spall, it gives a small impact. The damage then grows faster, because the rough spot damages the next balls: wear speeds itself up.

That shape matters for this lesson. A wearing bearing does not degrade in a straight line; it degrades slowly at first and then faster and faster. An **exponential** curve (one that grows by the same percentage every day) is a common first model for that.

Bad lubrication, misalignment and an unbalanced load produce similar signs: more vibration, more heat.

### The sensors

![An electric motor with cooling fins mounted on a steel frame; three small cylindrical sensors are screwed onto the motor housing near the bearings, each circled in red, with thin black cables taped to the frame](images/vibration-sensors-on-motor.jpg)

*Vibration sensors on an electric motor, circled in red. Each small cylinder is an accelerometer screwed to the housing close to a bearing, because vibration is strongest where the bearing sits. The cables run to a measuring instrument; in a permanent installation they run to a vibration transmitter or a PLC input.*

- An **accelerometer** measures vibration. Measurement electronics turn its signal into a **vibration velocity** in millimetres per second. The usual single number is the **RMS** (root mean square), a kind of average size of the vibration over a short time. Low and steady means healthy. Rising means something is changing.
- A **temperature sensor** on the bearing housing, often a PT100 like the one in [lesson 13](../13-anomaly-detection/). Friction from damage and poor lubrication produces heat. Temperature usually reacts later than vibration, so it confirms rather than warns.

For our bottle line we add two values to the PLC: vibration in mm/s and bearing temperature in °C, read and stored like every other tag. Where real limits come from: vibration severity zones for many machine types are defined in the ISO 20816 series (which replaced ISO 10816), and the machine maker may give its own limits. We could not check the paid standard text while writing, so this lesson uses **4.5 mm/s as an example replacement limit**, not as a figure from the standard.

## The data: 200 days of the conveyor motor bearing

[`lab/generate_data.py`](lab/generate_data.py) simulates hourly readings from 1 April 2026 for 200 days (4800 rows, 149 KB, seeded so you get the same numbers):

| Column | Meaning |
|---|---|
| `ts` | hour of the reading |
| `vibration_mm_s` | vibration velocity RMS, mm/s |
| `bearing_temp_c` | bearing housing temperature, °C |

The story inside the numbers:

- **Days 0–94: healthy.** Vibration around 1.1 mm/s. Readings vary ±8% from hour to hour (measurement noise), and they are about 10% lower at night (22:00–06:00) because the line runs a lighter load. Temperature around 49 °C, warmer by day.
- **Day 95: a small defect starts.** From then on, the part of the vibration *above* the healthy level grows by about 3.6% per day. That is exponential growth.
- **Temperature follows**, slowly: about 5 °C warmer by the end.

The generator also prints the day the noise-free curve reaches the limit, so we can grade our estimates later:

```
wrote bearing_hourly.csv: 4800 rows, 149 KB
noise-free daytime vibration reaches 4.5 mm/s on day 178.0
```

In the measured data, the **daily mean** first reaches 4.5 mm/s on day 178. That day is our "truth": the RUL on any earlier day is 178 minus that day. On a real machine you only learn this number afterwards.

## Degradation trends: from noisy readings to a slope

### What a degradation trend is

A **degradation trend** is the slow, steady change of a condition signal as a part wears. The difficulty is that the trend is much smaller than the noise. On a healthy week, hourly vibration jumps around with a standard deviation of 0.10 mm/s, while the early damage adds about 0.01 mm/s per day. You cannot see that by looking at hourly readings.

### What happens, step by step

[`lab/trend.py`](lab/trend.py) does three things:

1. **Resample to one value per day.** `df.resample("1D").mean()` groups the 24 hourly readings of each day and averages them. Averaging cancels much of the random noise and also removes the day/night load pattern, because every day contains the same mix of day and night hours.
2. **Smooth with a 7-day rolling mean.** `daily["vibration_mm_s"].rolling(7).mean()` averages the last seven days, which removes what is left of the day-to-day noise and any weekly pattern.
3. **Fit a straight line to the last 30 days** and read its slope. `np.polyfit(days, values, 1)` returns the slope and the intercept of the best straight line through the points (the line with the smallest squared errors). The slope is "mm/s per day".

```python
daily = df.resample("1D").mean()
daily["vib_7d"] = daily["vibration_mm_s"].rolling(7).mean()
slope = np.polyfit(win["day"], win["vibration_mm_s"], 1)[0]   # mm/s per day
```

`np.polyfit` returns the coefficients **highest power first**: for degree 1 that is `[slope, intercept]`. The numpy documentation recommends the newer `numpy.polynomial.Polynomial.fit` for new code because it is numerically more stable; `polyfit` is used here because it is shorter to read and is still fully supported.

### On the bottle line

```
hourly std of vibration on a healthy week: 0.101 mm/s
daily-mean std on the same weeks:         0.016 mm/s

 day  date        vib 7d  slope 30d     temp 7d  slope 30d
  40  2026-05-11   1.07   +0.0000/day    49.3   -0.001/day
  80  2026-06-20   1.07   +0.0001/day    49.2   -0.000/day
 100  2026-07-10   1.09   +0.0008/day    49.3   -0.000/day
 120  2026-07-30   1.30   +0.0103/day    49.6   +0.017/day
 140  2026-08-19   1.72   +0.0192/day    50.4   +0.035/day
 160  2026-09-08   2.58   +0.0417/day    51.8   +0.066/day
```

Read it top to bottom:

- Daily averaging cut the noise from 0.101 to 0.016 mm/s, more than six times less. That is what makes a 0.01 mm/s-per-day change visible at all.
- Days 40 and 80: slope zero. Healthy.
- Day 100: five days after the defect started, the vibration slope is barely above zero and the temperature slope is still zero. Nobody would act on this.
- Day 120: vibration slope +0.0103 mm/s per day, the 7-day mean up from 1.07 to 1.30. Clearly rising. Temperature has only just started (+0.017 °C per day).
- Days 140 and 160: the slope doubles every 20 days or so. Not a straight line: the wear is speeding up.

![Animation over 183 days. Top panel: hourly vibration readings as faint grey dots, daily means as dark dots and a blue 7-day mean line, flat near 1.1 mm/s until about day 100, then curving upward and crossing the red dashed replacement limit of 4.5 mm/s near day 178. Bottom panel: bearing temperature, flat near 49 °C, rising later and more gently to about 55 °C](images/degradation-trend.gif)

*Grey: every third hourly reading. Dark dots: daily means. Lines: 7-day means. Vibration (blue) leaves its flat line weeks before temperature (amber) does, which is why vibration is the main signal for bearing condition and temperature is the confirmation.*

**Why factories do it this way.** Trend detection on daily or weekly aggregates is the core of most condition-monitoring programs. Maintenance planners think in days and weeks, not seconds, and averages are far more stable than single readings. The raw high-rate data is still kept for experts who look at vibration spectra (see [What real systems add](#what-real-systems-add)).

**Web developer comparison.** This is the same as plotting daily p95 latency instead of every request: the raw stream is too noisy to see a regression that adds 1 ms per day.

## Remaining useful life: extend the trend to the limit

### What it is

The **remaining useful life** (RUL) is the estimated time left before a part reaches the end of its useful life. Here, "end of useful life" means the daily mean vibration reaches our 4.5 mm/s replacement limit. RUL is measured in the unit planners use: days.

The simplest way to estimate it is **extrapolation**: fit a curve to the recent trend, extend the curve into the future, find the day it crosses the limit, and subtract today.

### Two models

[`lab/rul.py`](lab/rul.py) fits two curves to the last 30 daily means, using only data up to "today" (it never peeks ahead):

**Linear model.** `vib = a + b·day`. Fit with `np.polyfit(day, vib, 1)`. The crossing day is where the line reaches the limit:

```
day_cross = (LIMIT − a) / b
```

**Exponential model.** The part above the healthy level grows by a fixed percentage per day: `vib − healthy = e^(c + k·day)`. Taking the natural logarithm turns that into a straight line, `ln(vib − healthy) = c + k·day`, which `np.polyfit` can fit:

```python
excess = win["vibration_mm_s"] - healthy          # healthy = 1.067 mm/s, mean of days 7-60
keep = excess > 0.02                               # log() needs positive values
k, c = np.polyfit(win.loc[keep, "day"], np.log(excess[keep]), 1)
day_cross = (np.log(LIMIT - healthy) - c) / k
```

`k` is the daily growth rate: k = 0.035 means about 3.6% more excess vibration every day.

### On the bottle line

```
healthy level 1.067 mm/s; daily mean first reaches 4.5 mm/s on day 178

today  true RUL   linear: cross  RUL    exponential: cross  RUL
  110      68    903.7  793.7          177.1   67.1
  120      58    429.0  309.0          143.8   23.8
  130      48    335.9  205.9          154.0   24.0
  140      38    283.5  143.5          170.2   30.2
  150      28    232.2   82.2          173.2   23.2
  160      18    204.0   44.0          175.5   15.5
  170       8    189.2   19.2          177.8    7.8
```

What the numbers say:

- **The straight line is dangerously optimistic.** On day 120 it promises 309 more days; the real answer is 58. It is fitted to the early, slow part of an accelerating curve, so it always lags behind. Even on day 170, with 8 days left, it says 19.
- **The exponential model is close from day 140 on**, and on the safe side before that. On day 120 and 130 it says about 24 days when 58 and 48 remain: too pessimistic, because the early excess vibration is tiny and noisy, and the log of a tiny noisy number swings a lot.
- **Day 110 looks perfect (67 vs 68) by luck.** That fit rests on a handful of points barely above the noise. Never trust a single early estimate.
- **Both estimates change every day.** RUL is not a number you compute once. It is re-estimated every day with the newest data, and it should converge as the end approaches.

![Animation from day 110 to day 178. Daily mean vibration points accumulate; a blue shaded band marks the last 30 days. A grey dashed straight line and a blue exponential curve are fitted to that window and extended to the red 4.5 mm/s limit. A side panel shows linear and exponential RUL for each day; on day 154 an amber "work order raised" box appears; on day 178 the limit is reached and the panel shows 24 days of warning](images/rul-extrapolation.gif)

*Shaded band: the 30 days used for each fit. Grey dashed: the straight line, which crosses the limit far to the right. Blue: the exponential curve; the blue dot is where it reaches the limit, and the distance from "today" to that dot is the RUL.*

**Why factories do it this way.** Trend extrapolation is transparent. A maintenance planner can look at the chart and see why the system says "about 20 days". More advanced methods exist (see below), but they need many recorded run-to-failure histories, which most plants do not have for a given bearing on a given conveyor.

## From RUL to a work order

### What it is

An RUL number is only useful if it triggers an action at the right time. The action is a **work order**: a task in the maintenance system to get the part and replace it in a planned stop. The right time depends on the **lead time**: how long it takes to get a spare part and book a stop. Add a **safety margin** for estimates that are too optimistic.

```
act when RUL ≤ lead time + margin
```

Reliability engineers describe the same window with the **P-F interval**: the time between the point where a coming failure first becomes detectable (P, potential failure) and the point where the part actually fails (F, functional failure). Predictive maintenance only works if you measure often enough, and act fast enough, to fit inside that interval.

![A technician looks through the empty stator of an electric motor, ringed with copper windings; in front of him is the end of the rotor shaft with a round steel part mounted on it](images/motor-bearing-replacement.jpg)

*Bearing replacement on an electric motor. The copper ring in the foreground is the stator with its windings; in the middle is the end of the rotor shaft, where the bearing sits. The photo comes from a bearing replacement job (U.S. Navy). This job takes the motor apart, so it belongs in a planned stop with the part ready, not in the middle of a shift.*

### On the bottle line

[`lab/plan.py`](lab/plan.py) re-runs both models every day from day 100, with a 14-day lead time and a 7-day margin, and raises a work order the first day the exponential RUL is 21 days or less:

```
act when estimated RUL <= 21 days

day  lin RUL  exp RUL
100     4034      n/a
110      794       67
120      309       24
130      206       24
140      143       30
150       82       23

day 154: exponential RUL 20.1 days -> raise work order
limit actually reached on day 178: 24 days of warning
the linear model would have raised it on day 169: 9 days of warning
```

The exponential model gives 24 days of warning, more than the 21 needed: the part arrives on day 168 and the bearing is swapped in a planned stop 10 days before the limit. The linear model would have raised the order on day 169, with only 9 days left, less than the 14-day lead time. The part would arrive after the bearing reached the limit: the plan fails and you are back to reactive maintenance.

Choosing the model was the difference between a planned stop and a breakdown. That is why you always backtest an RUL method on history before relying on it, as `rul.py` does: pretend it is day 120, 130, and so on, and compare the estimate with what really happened.

### In the Mini Line Monitor

Add a daily job (a cron job or a Go ticker running once a day) that reads the last 30 daily means from TimescaleDB, fits the model, and writes `(day, rul_linear, rul_exp)` to a table. The dashboard shows a "bearing RUL" tile and the trend chart from this lesson. When RUL drops below lead time plus margin, the job creates a work order, for example by calling the maintenance system's API or sending a message to the planner. The job only reads machine data; it never writes to the PLC.

## What real systems add

This lesson uses the simplest method that works. Real condition-monitoring systems usually add:

- **Vibration spectra.** Instead of one RMS number, they look at the frequencies in the vibration (a **spectrum**, computed with a fast Fourier transform). Damage on the outer ring, inner ring or balls each knocks at its own frequency, calculated from the bearing's geometry and the shaft speed, so experts can tell which part is failing.
- **Normalising for operating conditions.** Vibration and temperature depend on load and speed. Our simulation hid that with a simple day/night load factor. Real systems compare readings at similar load, or include load as a model input.
- **Uncertainty.** Instead of "20 days", give "between 14 and 30 days". A simple way: fit on several window lengths (20, 30, 45 days) and report the range.
- **Data-driven models.** With many run-to-failure histories of similar parts, machine-learning models can learn RUL directly. The NASA turbofan engine degradation simulation data set (C-MAPSS) is a well-known public example for practising this.
- **Health indices.** Several signals (vibration, temperature, current) combined into one 0–100 "health" number, often with the anomaly detectors of lesson 13 underneath.

## Hands-on lab

All code is in [`lab/`](lab/). Every command below was run while writing this lesson and the outputs are real.

| File | What it is |
|---|---|
| [`generate_data.py`](lab/generate_data.py) | simulates 200 days of hourly bearing data |
| [`data/bearing_hourly.csv`](lab/data/bearing_hourly.csv) | its output (149 KB) |
| [`trend.py`](lab/trend.py) | daily means, 7-day rolling mean, 30-day slopes; writes `data/bearing_daily.csv` |
| [`rul.py`](lab/rul.py) | linear and exponential RUL, backtested on days 110–170 |
| [`plan.py`](lab/plan.py) | daily re-estimation and the work-order decision |

### Step 1: generate the data

```bash
cd phase-5-ai-on-plant-data/14-predictive-maintenance/lab
uv run --with numpy --with pandas python generate_data.py
```

Expected output:

```
wrote bearing_hourly.csv: 4800 rows, 149 KB
noise-free daytime vibration reaches 4.5 mm/s on day 178.0
```

### Step 2: find the trend

```bash
uv run --with numpy --with pandas python trend.py
```

Expected output:

```
hourly std of vibration on a healthy week: 0.101 mm/s
daily-mean std on the same weeks:         0.016 mm/s

 day  date        vib 7d  slope 30d     temp 7d  slope 30d
  40  2026-05-11   1.07   +0.0000/day    49.3   -0.001/day
  80  2026-06-20   1.07   +0.0001/day    49.2   -0.000/day
 100  2026-07-10   1.09   +0.0008/day    49.3   -0.000/day
 120  2026-07-30   1.30   +0.0103/day    49.6   +0.017/day
 140  2026-08-19   1.72   +0.0192/day    50.4   +0.035/day
 160  2026-09-08   2.58   +0.0417/day    51.8   +0.066/day

wrote data/bearing_daily.csv
```

### Step 3: estimate the remaining useful life

```bash
uv run --with numpy --with pandas python rul.py
```

Expected output:

```
healthy level 1.067 mm/s; daily mean first reaches 4.5 mm/s on day 178

today  true RUL   linear: cross  RUL    exponential: cross  RUL
  110      68    903.7  793.7          177.1   67.1
  120      58    429.0  309.0          143.8   23.8
  130      48    335.9  205.9          154.0   24.0
  140      38    283.5  143.5          170.2   30.2
  150      28    232.2   82.2          173.2   23.2
  160      18    204.0   44.0          175.5   15.5
  170       8    189.2   19.2          177.8    7.8
```

Try it: change `WINDOW = 30` to `15` in `rul.py` and run again. Shorter windows react faster but jump around more.

### Step 4: decide when to act

```bash
uv run --with numpy --with pandas python plan.py
```

Expected output:

```
act when estimated RUL <= 21 days

day  lin RUL  exp RUL
100     4034      n/a
110      794       67
120      309       24
130      206       24
140      143       30
150       82       23

day 154: exponential RUL 20.1 days -> raise work order
limit actually reached on day 178: 24 days of warning
the linear model would have raised it on day 169: 9 days of warning
```

`n/a` on day 100 means the exponential fit had fewer than 10 days with vibration clearly above the healthy level, so it refused to guess. That is deliberate: no estimate is better than a wild one.

### Step 5 (optional): re-render the animations

From the repository root, after step 2:

```bash
uv run --with pillow --with pandas python tools/animations/p5_degradation_trend.py
uv run --with pillow --with pandas --with numpy python tools/animations/p5_rul_extrapolation.py
uv run --with pillow --with pandas python tools/animations/p5_maintenance_strategies.py
```

## Common mistakes

- **Fitting a straight line to accelerating wear.** It underestimates the speed of the last weeks and gives a long, comfortable, wrong RUL (309 days instead of 58 on day 120). Plot the data first; if the slope keeps growing, try an exponential model.
- **Taking the log of zero or negative numbers.** `np.log` of a value ≤ 0 gives `-inf` or `nan` with a `RuntimeWarning: divide by zero encountered in log` or `invalid value encountered in log`, and `polyfit` then fails or returns nonsense. Subtract the healthy level only where the result is clearly positive, as `rul.py` does with `excess > 0.02`.
- **Swapping slope and intercept.** `np.polyfit(x, y, 1)` returns `[slope, intercept]`, highest power first. `a, b = np.polyfit(...)` with `a` meant as the intercept silently gives wrong crossing days.
- **Using data from the future.** When you backtest, fit only on data up to "today". Fitting on the whole history and then "predicting" a day in the middle makes any model look perfect.
- **Trends that are really load changes.** If the line runs faster from one week, vibration rises without any wear. Compare readings at the same load, or record the speed next to the vibration.
- **A missing day breaks the rolling mean.** `rolling(7).mean()` returns NaN for any window containing a NaN. If the sensor was offline for a day, decide explicitly: skip the day, or fill it, and note which.

## Check your understanding

1. On day 150 the exponential model says the bearing reaches the limit on day 173.2. What is the RUL, and if the lead time is 14 days and the margin 7, should you raise a work order today?

   <details><summary>Answer</summary>RUL = 173.2 − 150 = 23.2 days. The action threshold is 14 + 7 = 21 days. 23.2 > 21, so not yet. The lab raises it on day 154, when the estimate first drops to 20.1 days.</details>

2. Why does averaging 24 hourly readings into one daily mean make the trend visible, and what else does it remove besides random noise?

   <details><summary>Answer</summary>Random measurement noise partly cancels when you average many readings, so the day-to-day variation drops (here from 0.101 to 0.016 mm/s) and a change of 0.01 mm/s per day becomes visible. Because every day has the same mix of day and night hours, the daily mean also removes the day/night load pattern.</details>

3. The linear model said "309 days left" on day 120; the truth was 58. Explain the error in one sentence about the shape of bearing wear.

   <details><summary>Answer</summary>Bearing damage feeds on itself, so the vibration grows faster and faster (roughly exponentially), and a straight line fitted to the slow early part extends that slow pace into the future.</details>

4. Vibration started rising around day 100, temperature clearly only after day 130. What does that tell you about which sensor to alarm on first?

   <details><summary>Answer</summary>Vibration reacts to the mechanical damage directly and much earlier; temperature rises later, from friction once the damage is larger. Use vibration as the early warning and temperature as confirmation, or as a last-line alarm.</details>

5. Your RUL job writes "RUL = 3 days" on Monday and "RUL = 40 days" on Tuesday. Name two things you would check.

   <details><summary>Answer</summary>Whether the data changed in a way that is not wear, for example a sensor offline (missing or zero values), a load or speed change, or a bearing replaced on Monday without resetting the history. And whether the fit window contains too few valid points, which makes the exponential fit unstable. A trustworthy RUL changes smoothly from day to day.</details>

## Further reading

- [Predictive maintenance (Wikipedia)](https://en.wikipedia.org/wiki/Predictive_maintenance) — strategies and common condition-monitoring techniques.
- [Remaining useful life (Wikipedia)](https://en.wikipedia.org/wiki/Remaining_useful_life) — definition and the main families of RUL methods.
- [Rolling-element bearing (Wikipedia)](https://en.wikipedia.org/wiki/Rolling-element_bearing) — how bearings are built and how they fail.
- [numpy.polyfit](https://numpy.org/doc/stable/reference/generated/numpy.polyfit.html) — the least-squares fit used here, and its coefficient order.
- [numpy.polynomial.Polynomial.fit](https://numpy.org/doc/stable/reference/generated/numpy.polynomial.polynomial.Polynomial.fit.html) — the newer, recommended fitting API.
- [pandas: DataFrame.resample](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.resample.html) — turning hourly readings into daily means.
- [pandas documentation](https://pandas.pydata.org/docs/) — everything else used in the lab.
- [AI and Data Scientist roadmap (roadmap.sh)](https://roadmap.sh/ai-data-scientist) — the wider data-science path.

## Image credits

| File | Source | Author | Licence |
|---|---|---|---|
| `ball-bearing-6203.jpg` | [Second half of 20th century ball bearing 6203 C3 M7 by RKW.jpg](https://commons.wikimedia.org/wiki/File:Second_half_of_20th_century_ball_bearing_6203_C3_M7_by_RKW.jpg) | R. Henrik Nilsson | CC BY 4.0 |
| `vibration-sensors-on-motor.jpg` | [Schwingungsmessung.jpg](https://commons.wikimedia.org/wiki/File:Schwingungsmessung.jpg) | Wikingutz | CC BY-SA 4.0 |
| `motor-bearing-replacement.jpg` | [US Navy 070311-N-7780S-001 … bearing replacement maintenance on an electric motor …](https://commons.wikimedia.org/wiki/File:US_Navy_070311-N-7780S-001_Electrician%27s_Mate_3rd_Class_Alexander_Golis_performs_bearing_replacement_maintenance_on_an_electric_motor_aboard_Nimitz-class_aircraft_carrier_USS_John_C._Stennis_(CVN_74).jpg) | U.S. Navy photo by Mass Communication Specialist Seaman Apprentice Kyle Steckler | Public domain |

The GIFs are generated by [`tools/animations/p5_degradation_trend.py`](../../tools/animations/p5_degradation_trend.py), [`p5_rul_extrapolation.py`](../../tools/animations/p5_rul_extrapolation.py) and [`p5_maintenance_strategies.py`](../../tools/animations/p5_maintenance_strategies.py) from this lesson's lab data, and are released with this repository.
