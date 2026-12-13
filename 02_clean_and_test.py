"""
Step 2. Clean data_raw.csv -> data_clean.csv, then test 2 hypotheses.  Run: python 02_clean_and_test.py
"""
import json, numpy as np, pandas as pd
from scipy import stats
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

log = []
def L(msg): log.append(msg); print(msg)

raw = pd.read_csv("data_raw.csv", dtype=str)
L(f"1. Raw rows: {len(raw)}")

# 1 duplicates
before = len(raw); df = raw.drop_duplicates().copy()
L(f"2. Exact duplicate rows removed: {before-len(df)} (flight_id duplicated afterwards: {df.flight_id.duplicated().sum()})")

# 2 dates: two formats (YYYY-MM-DD and DD.MM.YYYY)
d1 = pd.to_datetime(df.flight_date, format="%Y-%m-%d", errors="coerce")
d2 = pd.to_datetime(df.flight_date, format="%d.%m.%Y", errors="coerce")
df["flight_date"] = d1.fillna(d2)
L(f"3. Dates unified to ISO; unparsed dates: {df.flight_date.isna().sum()}")

# 3 route text
df["route"] = df.route.str.upper().str.replace("–", "-", regex=False).str.strip()
assert (df.route == df.origin + "-" + df.destination).all()
L("4. Route text normalised (upper case, one dash); equals origin-destination for every row")

# 4 numeric types and units
for c in ["distance_km","rotation_no","planned_turnaround_min","prev_arr_delay_min","weather_flag"]:
    df[c] = pd.to_numeric(df[c], errors="coerce")
df["dep_delay_min"] = pd.to_numeric(df.dep_delay_min.str.replace(" min", "", regex=False), errors="coerce")
L("5. 'NN min' text turned into numbers (units: minutes everywhere)")

# 5 impossible values in the target
bad = df.dep_delay_min.isin([-999, 1440])
L(f"6. Target codes -999 (no data) and 1440 (typo = whole day) set to missing and rows dropped: {bad.sum()}")
df = df[~bad].copy()
L(f"   Real long delays kept: max delay = {df.dep_delay_min.max():.0f} min; flights >180 min late = {(df.dep_delay_min>180).sum()} (weather/rotation chains are plausible, so kept; median-based check added)")
L(f"   Early departures (negative delay) kept: {(df.dep_delay_min<0).sum()}, min = {df.dep_delay_min.min():.0f} min (departing early is a valid value)")

# 6 missing values (not imputed; each choice explained)
L(f"7. Missing weather_flag: {df.weather_flag.isna().sum()} rows. Kept as missing (not guessed). Used only in the robustness check.")
m = df[(df.rotation_no>1)&df.planned_turnaround_min.isna()]
L(f"8. Missing planned_turnaround for rotation>1: {len(m)} rows. Kept in file, excluded from hypothesis 2 only.")
L(f"9. First flights of the day (rotation 1) have no previous flight: prev_arr_delay and planned_turnaround are structurally missing (kept as empty, not 0).")

# 7 derived columns
df["month"] = df.flight_date.dt.month
df["dep_hour"] = df.sched_dep_time.str[:2].astype(int)
df["season"] = df.month.map(lambda m: "winter" if m in (1,2) else "spring" if m in (3,4,5) else "summer")
df["rotation_group"] = np.where(df.rotation_no==1, "1st", np.where(df.rotation_no==2, "2nd", "3rd+"))
df["is_delayed15"] = (df.dep_delay_min > 15).astype(int)
df["turnaround_group"] = np.where(df.planned_turnaround_min.isna(), None,
                         np.where(df.planned_turnaround_min<=35, "tight(<=35)", "loose(>35)"))
for c in ["distance_km","rotation_no","weather_flag"]: df[c] = df[c].astype("Int64")
df = df.sort_values(["flight_date","aircraft_id","rotation_no"]).reset_index(drop=True)
df.to_csv("data_clean.csv", index=False, date_format="%Y-%m-%d")
L(f"10. Clean rows: {len(df)}, columns: {df.shape[1]}; OTP (<=15 min) all = {1-df.is_delayed15.mean():.3f}; Jun-Aug = {1-df[df.month>=6].is_delayed15.mean():.3f}")

# ---------------- hypotheses ----------------
res = {}
# Pair 1: delay chain. H0: mean delay equal for 1st flights and 3rd+ flights
a = df[df.rotation_group=="1st"].dep_delay_min; b = df[df.rotation_group=="3rd+"].dep_delay_min
t, p = stats.ttest_ind(b, a, equal_var=False)
diff = b.mean()-a.mean(); se = np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
u, pu = stats.mannwhitneyu(b, a, alternative="two-sided")
nw = df[df.weather_flag==0]
a0 = nw[nw.rotation_group=="1st"].dep_delay_min; b0 = nw[nw.rotation_group=="3rd+"].dep_delay_min
t0, p0 = stats.ttest_ind(b0, a0, equal_var=False)
res["H1_delay_chain"] = dict(n_first=len(a), n_3plus=len(b), mean_first=a.mean(), mean_3plus=b.mean(),
    diff_min=diff, ci95=[diff-1.96*se, diff+1.96*se], t=t, p=p, mannwhitney_p=pu,
    median_first=a.median(), median_3plus=b.median(),
    no_weather_diff=b0.mean()-a0.mean(), no_weather_p=p0, reject_H0=bool(p<0.05))
# Pair 2: tight turnaround. H0: share of delayed flights equal for tight and loose turnaround (flights after the 1st)
x = df[df.turnaround_group.notna()]
ct = pd.crosstab(x.turnaround_group, x.is_delayed15)
chi2, pc, dof, _ = stats.chi2_contingency(ct, correction=False)
sh = x.groupby("turnaround_group").is_delayed15.mean()
n_ = ct.values.sum(); cramers = np.sqrt(chi2/n_)
res["H2_tight_turnaround"] = dict(n_tight=int(ct.loc["tight(<=35)"].sum()), n_loose=int(ct.loc["loose(>35)"].sum()),
    share_delayed_tight=sh["tight(<=35)"], share_delayed_loose=sh["loose(>35)"],
    diff_pp=100*(sh["tight(<=35)"]-sh["loose(>35)"]), chi2=chi2, dof=int(dof), p=pc, cramers_v=cramers,
    reject_H0=bool(pc<0.05))
res["otp"] = dict(all=1-df.is_delayed15.mean(), jun_aug=1-df[df.month>=6].is_delayed15.mean())
by_rot = df.groupby("rotation_no").agg(n=("flight_id","count"), mean_delay=("dep_delay_min","mean"), share_delayed=("is_delayed15","mean"))
res["by_rotation"] = by_rot.round(3).reset_index().to_dict("records")
json.dump(res, open("results.json","w"), indent=2, default=float)
L("\nRESULTS\n"+json.dumps({k:v for k,v in res.items() if k!="by_rotation"}, indent=1, default=float))
print(by_rot)

open("cleaning_log.txt","w").write("\n".join(log))
# figure for memo
fig, ax = plt.subplots(1, 2, figsize=(7.2, 2.3))
ax[0].bar(by_rot.index.astype(str), by_rot.share_delayed*100, color="#3b6ea5"); ax[0].set_title("Delayed >15 min, % by rotation no.", fontsize=8)
ax[0].set_xlabel("rotation number of the aircraft that day", fontsize=7)
ax[1].bar(["tight\n(<=35 min)","loose\n(>35 min)"], [sh["tight(<=35)"]*100, sh["loose(>35)"]*100], color=["#c0504d","#7a9a52"])
ax[1].set_title("Delayed >15 min, % by planned turnaround", fontsize=8)
for a_ in ax: a_.tick_params(labelsize=7)
plt.tight_layout(); plt.savefig("fig_memo.png", dpi=200)
