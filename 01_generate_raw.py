"""
Step 1. Build the SIMULATED raw dataset (data_raw.csv).
Real base (see data_note.pdf):
  * OTP Jan-Aug 2026 = 81%, Jun-Aug 2026 = 84% (BES.media / Bizmedia citing company + Eurocontrol)
  * OTP definition: departs <=15 min after schedule (DKNews / Bizmedia)
  * FlyArystan planning interval between flights ~30 min (BES.media)
  * Routes taken from news items: ALA-NQZ (FS7055), ALA-CIT (FS7105), SCO (Aktau) flights
Everything else (delays per flight) is generated with seed 42.
Run:  python 01_generate_raw.py
"""
import numpy as np, pandas as pd
from math import radians, sin, cos, asin, sqrt

SEED = 42
TARGET_OTP_JAN_AUG = 0.81          # real, from sources
rng = np.random.default_rng(SEED)

AIRPORTS = {"ALA": (43.352, 77.040), "NQZ": (51.022, 71.467), "CIT": (42.364, 69.479),
            "SCO": (43.860, 51.092), "AKX": (50.245, 57.206), "GUW": (47.122, 51.821)}
SPOKES = ["NQZ", "CIT", "SCO", "AKX", "GUW"]
SPOKE_P = [0.35, 0.25, 0.15, 0.13, 0.12]

def km(a, b):
    la1, lo1 = map(radians, AIRPORTS[a]); la2, lo2 = map(radians, AIRPORTS[b])
    h = sin((la2-la1)/2)**2 + cos(la1)*cos(la2)*sin((lo2-lo1)/2)**2
    return 2*6371*asin(sqrt(h))

N_AIRCRAFT = 8
DAYS = pd.date_range("2026-01-01", "2026-08-31")
MIN_TURN = 25            # minutes physically needed on ground
TURN_OPTIONS = [30, 35, 40, 45, 60, 90]
TURN_P       = [0.30, 0.22, 0.18, 0.12, 0.12, 0.06]

def weather_p(m):  # share of flights hit by bad weather (snow, fog, wind): winter high, summer low
    return {1: .30, 2: .27, 3: .15, 4: .08, 5: .06, 6: .05, 7: .05, 8: .05}[m]

def build(scale):
    rows, fid = [], 1
    for day in DAYS:
        for a in range(1, N_AIRCRAFT+1):
            if rng.random() < 0.10:                       # aircraft not flying (maintenance)
                continue
            n_legs = int(rng.choice([4, 5, 6], p=[.3, .45, .25]))
            t = int(rng.choice([6, 7, 8]))*60 + int(rng.integers(0, 40))   # first dep (minutes from 00:00)
            spoke = rng.choice(SPOKES, p=SPOKE_P)
            prev_arr_delay = np.nan
            for r in range(1, n_legs+1):
                o, d = ("ALA", spoke) if r % 2 == 1 else (spoke, "ALA")
                dist = km(o, d)
                block = int(dist/720*60 + 30)
                turn = int(rng.choice(TURN_OPTIONS, p=TURN_P)) if r > 1 else np.nan
                if r > 1: t = t_prev_arr + turn
                wx = rng.random() < weather_p(day.month)
                own = rng.lognormal(mean=1.6, sigma=0.9) * scale - 6          # own delay (can be early)
                if wx: own += rng.gamma(2.0, 9.0)
                prop = 0.0
                if r > 1 and not np.isnan(prev_arr_delay):
                    prop = max(0.0, prev_arr_delay - (turn - MIN_TURN)) * 0.9  # delay carried over, minus buffer
                dep_delay = own + prop
                arr_delay = dep_delay + rng.normal(-4, 6)
                rows.append(dict(flight_id=f"FS{fid:06d}", flight_date=day, aircraft_id=f"AC{a:02d}",
                                 origin=o, destination=d, rotation_no=r, sched_dep_min=t,
                                 distance_km=round(dist), planned_turnaround_min=turn,
                                 prev_arr_delay_min=None if r == 1 else round(prev_arr_delay),
                                 weather_flag=int(wx), dep_delay_min=round(dep_delay)))
                fid += 1
                prev_arr_delay = arr_delay
                t_prev_arr = t + block
    return pd.DataFrame(rows)

# calibrate 'scale' so that simulated OTP (dep delay <=15) over Jan-Aug matches the real 81%
lo, hi = 0.2, 3.0
for _ in range(14):
    mid = (lo+hi)/2
    rng = np.random.default_rng(SEED)
    d = build(mid); otp = (d.dep_delay_min <= 15).mean()
    lo, hi = (mid, hi) if otp > TARGET_OTP_JAN_AUG else (lo, mid)
scale = (lo+hi)/2
rng = np.random.default_rng(SEED)
df = build(scale)
print("scale", round(scale, 3), "rows", len(df), "OTP Jan-Aug", round((df.dep_delay_min <= 15).mean(), 3),
      "OTP Jun-Aug", round((df[df.flight_date.dt.month >= 6].dep_delay_min <= 15).mean(), 3))

# ---------- make it dirty (like a real scraped flight board) ----------
rng = np.random.default_rng(SEED+1)
df["sched_dep_time"] = df.sched_dep_min.map(lambda m: f"{(m//60)%24:02d}:{m%60:02d}")
df = df.drop(columns="sched_dep_min")
df["route"] = df.origin + "-" + df.destination
df["flight_date"] = df.flight_date.dt.strftime("%Y-%m-%d")
n = len(df)
idx = rng.choice(n, int(n*.10), replace=False)                       # mixed date formats
df.loc[idx, "flight_date"] = pd.to_datetime(df.loc[idx, "flight_date"]).dt.strftime("%d.%m.%Y")
idx = rng.choice(n, int(n*.05), replace=False)                       # messy route text
df.loc[idx, "route"] = df.loc[idx, "route"].str.lower().str.replace("-", "–")
df["dep_delay_min"] = df.dep_delay_min.astype(object)
idx = rng.choice(n, int(n*.02), replace=False)                       # unit text
df.loc[idx, "dep_delay_min"] = df.loc[idx, "dep_delay_min"].map(lambda v: f"{v} min")
idx = rng.choice(n, int(n*.005), replace=False); df.loc[idx, "dep_delay_min"] = -999   # sentinel
idx = rng.choice(n, 12, replace=False); df.loc[idx, "dep_delay_min"] = 1440            # typo, whole day
idx = rng.choice(n, int(n*.03), replace=False); df.loc[idx, "weather_flag"] = np.nan   # missing
idx = rng.choice(df.index[df.rotation_no > 1], int(n*.02), replace=False)
df.loc[idx, "planned_turnaround_min"] = np.nan
dup = df.sample(int(n*.02), random_state=SEED)                       # exact duplicates
df = pd.concat([df, dup]).sample(frac=1, random_state=SEED).reset_index(drop=True)
cols = ["flight_id","flight_date","aircraft_id","route","origin","destination","distance_km","sched_dep_time",
        "rotation_no","planned_turnaround_min","prev_arr_delay_min","weather_flag","dep_delay_min"]
df[cols].to_csv("data_raw.csv", index=False)
print("raw rows (with duplicates):", len(df))
