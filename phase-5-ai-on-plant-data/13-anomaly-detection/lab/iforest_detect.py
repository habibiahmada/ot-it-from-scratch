"""Step 3: Isolation Forest on two signals at once.

Features: motor temperature and bottles per minute. The model learns from the
settled, running minutes of day 1 and then judges days 2 and 3.

Run:  uv run --with numpy --with pandas --with scikit-learn python iforest_detect.py
"""

import pandas as pd
from sklearn.ensemble import IsolationForest

from common import load, report, split

FEATURES = ["motor_temp_c", "bottles_per_min"]

df = load()
train, test = split(df)
normal = train[train["settled"]]  # running, not warming up: the "normal" we want to learn
print(f"training on {len(normal)} minutes of day 1")

model = IsolationForest(
    n_estimators=200,      # 200 random trees instead of the default 100: steadier scores
    contamination=0.01,    # we accept that about 1% of normal minutes look odd
    random_state=42,       # same random cuts every run, so the output below repeats
)
model.fit(normal[FEATURES])
print(f"offset_ = {model.offset_:.3f}  (decision_function = score_samples - offset_)")

# the three outputs, for four example minutes
examples = pd.DataFrame(
    {"motor_temp_c": [44.8, 48.2, 53.9, 53.3], "bottles_per_min": [60, 25, 59, 63]},
    index=["normal minute", "jam 16:00", "spike 11:17", "overheat 14:10"],
)
examples["score_samples"] = model.score_samples(examples[FEATURES]).round(3)
examples["decision_function"] = model.decision_function(examples[FEATURES]).round(3)
examples["predict"] = model.predict(examples[FEATURES])
print(examples.to_string())

flag = pd.Series(model.predict(test[FEATURES]) == -1, index=test.index) & test["settled"]
row = report("D. Isolation Forest, running only", test, flag)
pd.DataFrame([row]).to_csv("data/iforest_summary.csv", index=False)

out = df[FEATURES + ["event", "settled"]].copy()
out["if_score"] = model.score_samples(df[FEATURES]).round(4)
out["if_flag"] = (model.predict(df[FEATURES]) == -1) & df["settled"]
out.to_csv("data/iforest_result.csv")
print("\nwrote data/iforest_result.csv and data/iforest_summary.csv")
