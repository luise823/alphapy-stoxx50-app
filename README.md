# Alphapy Fund – EURO STOXX 50 FF3 Enhanced: interactive backtest

Streamlit app for our 2270 Financial Modeling group assignment (Moodle group AG).
It reruns the backtest from our notebook (notebook_v6) with assumptions you choose: the
tilt per factor score, the value/growth cut-off, which factors are used, transaction
costs, a management fee and the costs on the benchmark. It shows the growth of 1 EUR
against the benchmark and the official EURO STOXX 50 (with dividends), the fund's
cumulative outperformance, the performance measures, returns per holding year, calendar
year and half-year, turnover, size-only and value-only tilts, the latest holdings,
sector and country exposure and the members left out for missing data.

**Live app:** https://alphapy-stoxx50-app-sxpg3vge98ofe6abbhujtn.streamlit.app/

## Files
- `app.py`: the page (inputs, charts, tables)
- `strategy.py`: the calculations, copied step by step from the notebook
- `data/`: a snapshot of the notebook's data (Yahoo Finance and FRED), exported with the
  last cell of the notebook, so the app shows the same numbers as the notebook
- `requirements.txt`: Python packages
- `notebook_export_cell.py`: the export cell to paste at the end of the notebook

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Update the data
Open the notebook in Google Colab, add a new code cell at the very end (Step 9) and paste
in `notebook_export_cell.py`. Choose **Runtime → Run all**. The cell downloads
`app_data.zip` with five CSV files. Unzip it and upload the `data` folder to this repository.

## Defaults
The defaults are the notebook's settings: tilt 0.5 pp, cut-off 30%, size and value, 20 bps
transaction costs on the fund and the benchmark, no management fee and no ETF fee. With
these settings the performance table equals the notebook's Step 6e table (from our run on
1 December 2026: fund 12.20% gross and 12.11% net compound annual return, benchmark 10.68%
gross and 10.60% net).
