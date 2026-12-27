# Zippto Night Owl analysis

Reproducible analysis of the supplied Zippto Night Owl dataset.

## Run

```powershell
python -m pip install pandas numpy scipy streamlit
python analyze_zippto.py
streamlit run dashboard.py
```

When running locally, open [http://127.0.0.1:8501](http://127.0.0.1:8501). Keep the Streamlit process running while using the dashboard.

The analysis writes a full local file to `analysis/clean_since_launch.csv` and a compressed online-safe dashboard file to `public_dashboard.csv.gz`. The public file replaces raw order and customer IDs with fresh opaque references. The dashboard supports city, day/night, week, and experiment-group filters, plus order drill-down.

## Deliverables

- [Answer table, query trail, cleaning ledger, experiment readout](answers.md)
- [CFO memo and AI judgment](cfo_memo.md)
- [`analyze_zippto.py`](analyze_zippto.py)
- [`dashboard.py`](dashboard.py)
- [Generated metrics](results.json)

The report and dashboard are local artifacts. Public GitHub hosting and a public dashboard URL require deployment from an account with those services configured.

## Online deployment

Push the project to a GitHub repository, then in Streamlit Community Cloud create an app from that repository with `dashboard.py` as the main file. Keep `public_dashboard.csv.gz`, `results.json`, and `requirements.txt` in the repository. Do not commit `dataset/` or `analysis/clean_since_launch.csv`.
