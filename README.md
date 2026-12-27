# Zippto Night Owl analysis

Reproducible analysis of the supplied Zippto Night Owl dataset.

## Run

```powershell
python -m pip install pandas numpy scipy streamlit
python analyze_zippto.py
streamlit run dashboard.py
```

The analysis writes `analysis/results.json` and `analysis/clean_since_launch.csv`. The dashboard supports city, day/night, week, and experiment-group filters, plus order drill-down. The source archive is extracted under `dataset/`.

## Deliverables

- [Answer table, query trail, cleaning ledger, experiment readout](analysis/answers.md)
- [CFO memo and AI judgment](analysis/cfo_memo.md)
- [`analyze_zippto.py`](analyze_zippto.py)
- [`dashboard.py`](dashboard.py)
- [Generated metrics](analysis/results.json)

The report and dashboard are local artifacts. Public GitHub hosting and a public dashboard URL require deployment from an account with those services configured.
