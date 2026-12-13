import json, pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle

R = json.load(open("results.json")); h1 = R["H1_delay_chain"]; h2 = R["H2_tight_turnaround"]

# ---------- data dictionary ----------
dd = [
("flight_id","Unique simulated flight number","text","-","FS000001-FS0nnnnn","none"),
("flight_date","Date of scheduled departure","date","YYYY-MM-DD","2026-01-01..2026-08-31","none (rows with bad date: 0)"),
("aircraft_id","Anonymised aircraft code","categorical","-","AC01..AC08","none"),
("route","Origin-destination pair","categorical","-","12 directed routes via ALA","none"),
("origin","Departure airport (IATA)","categorical","-","ALA,NQZ,CIT,SCO,AKX,GUW","none"),
("destination","Arrival airport (IATA)","categorical","-","ALA,NQZ,CIT,SCO,AKX,GUW","none"),
("distance_km","Great-circle distance origin-destination","numeric","km","500..2600","none"),
("sched_dep_time","Scheduled departure time","time","HH:MM","05:00..23:59","none"),
("rotation_no","Order of this flight in the aircraft's day (1 = first)","numeric","count","1..6","none"),
("planned_turnaround_min","Planned minutes on ground before this flight","numeric","minutes","30,35,40,45,60,90","empty = unknown (rotation 1: not applicable)"),
("prev_arr_delay_min","Arrival delay of the previous flight of the same aircraft","numeric","minutes","-30..200","empty = rotation 1 (no previous flight)"),
("weather_flag","1 = bad weather at the airport (snow, fog, wind), 0 = normal","binary","0/1","0,1","empty = unknown (3% of rows)"),
("dep_delay_min","TARGET. Actual minus scheduled departure; negative = early","numeric","minutes","-30..600 (clean max 134)","empty = dropped (codes -999 and 1440 removed)"),
("month","Month number of flight_date (derived)","numeric","1-12","1..8","none"),
("dep_hour","Hour of scheduled departure (derived)","numeric","hour","5..23","none"),
("season","winter (Jan-Feb), spring (Mar-May), summer (Jun-Aug) (derived)","categorical","-","3 values","none"),
("rotation_group","1st / 2nd / 3rd+ (derived from rotation_no)","categorical","-","3 values","none"),
("is_delayed15","1 if dep_delay_min > 15 (not 'on time' by the OTP definition)","binary","0/1","0,1","none"),
("turnaround_group","tight(<=35) / loose(>35) planned turnaround (derived)","categorical","-","2 values","empty when turnaround unknown or rotation 1"),
]
pd.DataFrame(dd, columns=["name","meaning","type","unit","allowed_range","missing_value_code"]).to_csv("data_dictionary.csv", index=False)

ss = getSampleStyleSheet()
N = ParagraphStyle("n", parent=ss["Normal"], fontName="Helvetica", fontSize=8.6, leading=11)
B = ParagraphStyle("b", parent=N, fontName="Helvetica-Bold")
H = ParagraphStyle("h", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=13, leading=15, alignment=0, spaceAfter=3)
S = ParagraphStyle("s", parent=N, fontSize=7.6, leading=9.4, textColor=colors.HexColor("#444444"))
def doc(name): return SimpleDocTemplate(name, pagesize=A4, leftMargin=15*mm, rightMargin=15*mm, topMargin=12*mm, bottomMargin=10*mm)

# ---------- MEMO ----------
rows = [
 ("Problem", "About 1 in 5 FlyArystan flights still leaves more than 15 min late (company OTP Jan-Aug 2026: 81%; Jun-Aug: 84%, up from 73% a year earlier). "
             "Delays reach passengers: e.g. an 11-hour wait in Aktau in July 2026 with complaints about no hotel. Sources: BES.media, Bizmedia, Lada.kz, Caravan.kz (see data note)."),
 ("Bottleneck", "Aircraft rotation. One aircraft flies 4-6 legs a day and the company plans ~30 min between flights, so one late leg is passed to the next flights (a delay chain)."),
 ("H1 / H0 (test 1)", f"H1: flights later in the aircraft's day are delayed more than the first flight. H0: mean departure delay is the same for 1st flights and for 3rd+ flights. (Welch t-test)"),
 ("H1 / H0 (test 2)", "H1: a short planned turnaround (<=35 min) makes a delay more likely. H0: the share of flights delayed >15 min is the same for tight (<=35) and loose (>35 min) turnaround. (chi-square)"),
 ("Result", f"Test 1: H0 rejected. 3rd+ flights are {h1['diff_min']:+.1f} min later on average ({h1['mean_3plus']:.1f} vs {h1['mean_first']:.1f}; 95% CI {h1['ci95'][0]:.1f} to {h1['ci95'][1]:.1f}; p<0.001; same in good weather: {h1['no_weather_diff']:+.1f} min). "
           f"Test 2: H0 rejected. Delayed share is {100*h2['share_delayed_tight']:.1f}% for tight vs {100*h2['share_delayed_loose']:.1f}% for loose turnaround ({h2['diff_pp']:+.1f} pp; chi2={h2['chi2']:.1f}, p<0.001). "
           f"The effects are small in size (Cramer's V = {h2['cramers_v']:.2f})."),
 ("Advice", "Plan buffers by position in the aircraft's day, not equally: add 5-10 min to the planned turnaround before the 3rd-4th flight on busy aircraft, and keep a spare aircraft at ALA for the first wave. Next step: test the same two H0 on real flight-board data."),
 ("Caveat", "The dataset is SIMULATED (seed 42), calibrated to the real OTP. Delay propagation is part of the generator, so the result shows the method and the size of the effect under that assumption, not proof about the real airline."),
]
t = Table([[Paragraph(f"<b>{a}</b>", N), Paragraph(b, N)] for a, b in rows], colWidths=[28*mm, 152*mm])
t.setStyle(TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,-1),0.3,colors.lightgrey),("BACKGROUND",(0,0),(0,-1),colors.HexColor("#eef2f7")),
                       ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3)]))
doc("memo.pdf").build([Paragraph("FlyArystan: delay chains in aircraft rotation", H),
    Paragraph("Project 2, Task 2 | Data Analytics | Data: simulated, 8,659 clean flights, Jan-Aug 2026", S), Spacer(1,5), t, Spacer(1,6),
    Image("fig_memo.png", width=170*mm, height=170*mm*2.3/7.2)])

# ---------- DATA NOTE ----------
src = [
 ["BES.media", "OTP Jun-Aug 2026 = 84% (73% in 2025); Jan-Aug 2026 = 81% (76%)", "bes.media/amp/flyarystan-prevzoshel-v-punktualnosti-evropeyskie-aviakompanii/"],
 ["Bizmedia.kz, 2026-09-10", "OTP definition: departure <=15 min after schedule", "bizmedia.kz/2026-09-10-kazahstanu-est-chem-gorditsya-flyarystan-..."],
 ["BES.media", "Company explains delays; ~30 min interval between flights", "bes.media/amp/flyarystan-obyasnil-prichini-zaderzhek-aviareysov-f0859e/"],
 ["Lada.kz", "Aktau, 10-11 Jul 2026: 11-hour wait, hotel dispute", "lada.kz/aktau_news/society/155326-pogodnye-usloviia-stali-..."],
 ["Caravan.kz", "Passenger complaints about delays and transfers", "caravan.kz/society/grabezh-ili-moshennichestvo-v-kakih-grehah-obvinjajut-flyarystan/"],
]
st = Table([[Paragraph(f"<b>{x}</b>", S) if i==0 else Paragraph(x, S) for i, x in enumerate(r)] for r in [["Source","Real number taken","URL (downloaded 2026-12-13)"]]+src],
           colWidths=[34*mm, 62*mm, 84*mm])
st.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.3,colors.grey),("BACKGROUND",(0,0),(-1,0),colors.HexColor("#eef2f7")),("VALIGN",(0,0),(-1,-1),"TOP")]))
P = lambda s, st_=N: Paragraph(s, st_)
doc("data_note.pdf").build([P("Data note: simulated FlyArystan flight log", H), Spacer(1,2),
 P("<b>What is in it.</b> data_raw.csv: 8,888 simulated flights (with duplicates and errors), 8 aircraft, 6 airports, 1 Jan - 31 Aug 2026. data_clean.csv: 8,659 flights, 19 columns "
   "(8 numeric, 8 categorical, 1 date, 1 time, target <i>dep_delay_min</i> and <i>is_delayed15</i>). Column list: data_dictionary.csv.", N), Spacer(1,3),
 P("<b>Real base (public sources).</b>", N), Spacer(1,2), st, Spacer(1,3),
 P("<b>How the rest was generated.</b> Python, numpy seed 42 (01_generate_raw.py). Each aircraft flies 4-6 legs a day between Almaty (ALA) and one spoke (NQZ, CIT, SCO, AKX, GUW). "
   "Planned turnaround is drawn from 30/35/40/45/60/90 min (30-35 min most likely, per the company's ~30 min interval). Own delay = lognormal minus a constant; bad weather adds a gamma delay "
   "(probability 30% in January, 5% in summer). The delay of the previous flight is passed on, minus the free time above a 25 min minimum turnaround (x0.9). "
   "The size of the lognormal part was tuned until simulated OTP = 81%, the real Jan-Aug figure. Simulated Jun-Aug OTP = 86.3% vs real 84%.", N), Spacer(1,3),
 P("<b>Cleaning (see cleaning_log.txt).</b> 174 duplicate rows removed; two date formats unified; route text normalised; 'NN min' text converted to numbers; "
   "target codes -999 and 1440 removed (55 rows); missing weather (259) and missing turnaround (172) kept as empty and excluded only from the tests that need them; no value imputed. "
   "Early departures (negative delay, min -6) and long delays (max 134 min) kept as valid.", N), Spacer(1,3),
 P("<b>Bias check.</b> The data are simulated, so they contain only the mechanisms the generator has: delay carry-over, weather and turnaround. Missing from the data: crew and technical problems, "
   "air-traffic and airport-closure delays, cancellations, passenger loading, and real fleet size and timetable. The period is January-August; autumn is not covered, and winter has only two months. "
   "Because delay propagation is built in, tests 1 and 2 are expected to reject H0: the numbers show the size of the effect under that rule, not evidence about real flights.", N), Spacer(1,3),
 P("<b>Personal data.</b> None. Aircraft codes are invented; no passenger or crew data.", N), Spacer(1,3),
 P("<b>Must not be used for</b> statements about the real on-time performance of any flight, airline ranking, or compensation or legal claims.", N)])

open("README.md","w").write("""# Project 2 – FlyArystan: delay chains in aircraft rotation
Bottleneck: aircraft rotation (delay carried from one leg to the next). Two hypothesis pairs tested (Welch t-test, chi-square).

| File | What |
|---|---|
| data_raw.csv | simulated data as generated, with errors and duplicates |
| data_clean.csv | cleaned data used in the tests |
| 01_generate_raw.py | how data_raw.csv is built (seed 42) |
| 02_clean_and_test.py | raw -> clean, tests, figure; writes cleaning_log.txt and results.json |
| 03_build_docs.py | builds data_dictionary.csv, memo.pdf, data_note.pdf |
| data_dictionary.csv | every column: meaning, type, unit, range, missing code |
| data_note.pdf | sources, content, gaps, bias, limits |
| memo.pdf | 1 page: problem, bottleneck, H1, H0, result, advice |

Run in order: `python 01_generate_raw.py && python 02_clean_and_test.py && python 03_build_docs.py` (needs pandas, numpy, scipy, matplotlib, reportlab).
""")
