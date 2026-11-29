# Alphapy EURO STOXX 50 FF3 Enhanced: interactive backtest

Streamlit app for our 2270 Financial Modeling group assignment (Moodle group AG).
It reruns the backtest from our notebook with assumptions you choose: the tilt per
factor score, the value/growth cut-off, which factors are used, transaction costs,
a management fee and costs on the benchmark. It shows cumulative performance against
the benchmark (starting at 1), the performance measures, returns per holding year,
turnover and the latest holdings.

**Live app:** [add the Streamlit URL here]

## Files
- `app.py`: the page (inputs, chart, tables)
- `strategy.py`: the calculations, copied step by step from the notebook
- `data/`: a snapshot of the notebook's data (Yahoo Finance and FRED), exported with the
  last cell of the notebook, so the app shows the same numbers as the notebook
- `requirements.txt`: Python packages

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```

## Update the data
Run the notebook in Google Colab, including the last cell (Step 8, export for the app).
It downloads `app_data.zip`. Unzip it and upload the `data` folder to this repository.

With the default settings (tilt 0.5 pp, cut-off 30%, size and value, 20 bps costs, no fees)
the results equal the notebook's Step 6e table.
