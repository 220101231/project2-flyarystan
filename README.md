# Project 2 – FlyArystan: delay chains in aircraft rotation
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
