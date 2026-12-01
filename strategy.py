"""Calculations for the Alphapy Fund – EURO STOXX 50 FF3 Enhanced app.

Every function here is a copy of a step in notebook_v6.ipynb, turned into a
function so the app can rerun it with different assumptions. With the default
settings (tilt 0.5 pp, value cut 30%, size and value, 20 bps costs on the fund
and the benchmark, no fees) the results are the same as in the notebook.

Data: the app reads the CSV files in data/, exported with the notebook's last
cell (Step 9, see the README):
  formation_inputs.csv  one row per June and stock: market caps and book equity (Step 4)
  monthly_returns.csv   monthly log returns in EUR, dividends included (Step 2)
  official_and_rf.csv   official EURO STOXX 50 without dividends (^STOXX50E) and with
                        dividends (SXRT.DE), and the risk-free rate (Steps 5b and 5d)
  left_out.csv          members left out of a June portfolio, with the reason (Step 4)
  sectors.csv           sector and listing country of each stock (Step 6h)
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import linregress

DATA = Path(__file__).parent / "data"


def load_data():
    """Read the CSV files exported from the notebook.

    The last two files are optional: if they are missing (an older export), the app
    hides the tables that need them.
    """
    inputs = pd.read_csv(DATA / "formation_inputs.csv", parse_dates=["date"])
    ret = pd.read_csv(DATA / "monthly_returns.csv", index_col=0, parse_dates=True)
    extra = pd.read_csv(DATA / "official_and_rf.csv", index_col=0, parse_dates=True)
    left_out = (pd.read_csv(DATA / "left_out.csv")
                if (DATA / "left_out.csv").exists() else None)
    sectors = (pd.read_csv(DATA / "sectors.csv").set_index("ticker")
               if (DATA / "sectors.csv").exists() else None)
    return inputs, ret, extra, left_out, sectors


# ---------------------------------------------------------------- Step 4
def form_portfolios(inputs, tilt=0.005, value_cut=0.30, use_size=True, use_value=True):
    """Size and value scores and fund weights for every June (notebook Step 4).

    Returns one row per June and stock with the scores, the index weight, the
    tilt and the fund weight. If a large tilt makes a fund weight negative, that
    weight is set to 0 and the June's weights are scaled back to 100%
    (the notebook instead stops with an error; this never happens at 0.5 pp).
    """
    out = []
    for june, df in inputs.groupby("date"):
        df = df.copy().reset_index(drop=True)
        n = len(df)

        # Size: split at the median (bottom half Small = +1, top half Big = -1)
        size_rank = df["me_june"].rank(method="first")
        df["smb"] = 0
        df.loc[size_rank <= n // 2, "smb"] = 1
        df.loc[size_rank > n - n // 2, "smb"] = -1

        # Value: book-to-market with Fama-French timing; bottom cut = Growth, top cut = Value
        df["bm"] = df["book_equity_eur"] / df["me_dec"]
        positive = df["bm"] > 0
        m = positive.sum()
        k = round(value_cut * m)
        bm_rank = df["bm"].where(positive).rank(method="first")
        df["hml"] = 0
        df.loc[bm_rank <= k, "hml"] = -1
        df.loc[bm_rank > m - k, "hml"] = 1

        df["w_index"] = df["me_june"] / df["me_june"].sum()
        df["tilt"] = tilt * (int(use_size) * df["smb"] + int(use_value) * df["hml"])
        df["w_fund"] = df["w_index"] + df["tilt"]
        df["clipped"] = df["w_fund"] < 0
        if df["clipped"].any():
            df["w_fund"] = df["w_fund"].clip(lower=0)
            df["w_fund"] = df["w_fund"] / df["w_fund"].sum()
        out.append(df)

    stock_df = pd.concat(out, ignore_index=True)
    stock_df["size_class"] = stock_df["smb"].map({1: "Small", 0: "Median", -1: "Big"})
    stock_df["value_class"] = stock_df["hml"].map({1: "Value", 0: "Neutral", -1: "Growth"})
    stock_df.loc[stock_df["bm"] <= 0, "value_class"] = "Unclassified"
    return stock_df


# ---------------------------------------------------------------- Step 5a
def holding_returns(stock_df, ret, weight_col):
    """Monthly log returns of a buy-and-hold portfolio, rebuilt each June (Step 5a)."""
    out = []
    for june in sorted(stock_df["date"].unique()):
        june = pd.Timestamp(june)
        w = stock_df[stock_df.date == june].set_index("ticker")[weight_col]
        months = ret.index[(ret.index > june) & (ret.index <= june + pd.DateOffset(years=1))]
        growth = ret.loc[months, w.index].fillna(0).cumsum().apply(np.exp)
        value = pd.Series(np.dot(w.values, growth.T), index=months)
        out.append(np.log(value) - np.log(value.shift(1, fill_value=1.0)))
    return pd.concat(out)


# ---------------------------------------------------------------- Step 6b
def turnovers(stock_df, ret, weight_col):
    """One-way turnover at each June: 100% at the first June, then drifted -> new weights (Step 6b)."""
    dates = sorted(stock_df["date"].unique())
    result = [1.0]
    for prev_june, curr_june in zip(dates[:-1], dates[1:]):
        prev_june, curr_june = pd.Timestamp(prev_june), pd.Timestamp(curr_june)
        w_start = stock_df[stock_df.date == prev_june].set_index("ticker")[weight_col]
        hold = ret.index[(ret.index > prev_june) & (ret.index <= curr_june)]
        g = ret.loc[hold, w_start.index].fillna(0).sum().apply(np.exp)
        w_drift = (w_start * g) / (w_start * g).sum()
        w_target = stock_df[stock_df.date == curr_june].set_index("ticker")[weight_col]
        idx = w_drift.index.union(w_target.index)
        result.append(0.5 * (w_target.reindex(idx, fill_value=0)
                             - w_drift.reindex(idx, fill_value=0)).abs().sum())
    return dates, result


def net_returns(gross, dates, tos, tc_rate=0.0020, annual_fee=0.0):
    """Deduct trading costs in the first month after each June (Step 6b) and an
    annual fee spread evenly over the months (not in the notebook; 0 = notebook)."""
    net = gross.copy()
    for d, to in zip(dates, tos):
        first = net.index[net.index > pd.Timestamp(d)]
        if len(first) > 0:
            net.loc[first[0]] += np.log(1 - to * tc_rate)
    if annual_fee:
        net = net + np.log(1 - annual_fee / 12)
    return net


# ---------------------------------------------------------------- whole backtest
def run_backtest(inputs, ret, extra, tilt=0.005, value_cut=0.30, use_size=True,
                 use_value=True, tc_rate=0.0020, fund_fee=0.0,
                 bench_costs=True, bench_fee=0.0):
    """Run Steps 4-6b with the chosen assumptions. Returns (perf, stock_df, info).

    As in notebook v6, the benchmark pays the same transaction cost rate on its own
    turnover by default (bench_costs=True), and the net fund is compared with the
    net benchmark.
    """
    stock_df = form_portfolios(inputs, tilt, value_cut, use_size, use_value)
    perf = pd.DataFrame({"fund": holding_returns(stock_df, ret, "w_fund"),
                         "benchmark": holding_returns(stock_df, ret, "w_index")})
    for col in ["official", "official_tr", "rf"]:
        if col in extra:
            perf[col] = extra[col].reindex(perf.index)

    dates, to_fund = turnovers(stock_df, ret, "w_fund")
    perf["fund_net"] = net_returns(perf["fund"], dates, to_fund, tc_rate, fund_fee)
    _, to_bench = turnovers(stock_df, ret, "w_index")
    perf["benchmark_net"] = net_returns(perf["benchmark"], dates, to_bench,
                                        tc_rate if bench_costs else 0.0, bench_fee)
    info = {"turnover_fund": dict(zip(dates, to_fund)),
            "turnover_benchmark": dict(zip(dates, to_bench)),
            "clipped": int(stock_df["clipped"].sum())}
    return perf, stock_df, info


# ---------------------------------------------------------------- Step 6e
def measures(r, bench, rf, is_benchmark=False):
    """Performance measures from monthly log returns (Step 6e)."""
    ex = r - rf
    wealth = np.exp(r.cumsum())
    peak = np.maximum(wealth.cummax(), 1.0)
    m = {"Annualized average return": 12 * r.mean(),
         "Compound annual return": np.exp(12 * r.mean()) - 1,
         "Volatility (annualized)": np.sqrt(12) * r.std(),
         "Sharpe ratio": 12 * ex.mean() / (np.sqrt(12) * ex.std()),
         "Maximum drawdown": (1 - wealth / peak).max()}
    if is_benchmark:
        m.update({"Alpha (annualized)": 0.0, "t-stat of alpha": np.nan,
                  "Beta (not annualized)": 1.0, "Tracking error (annualized)": 0.0,
                  "Information ratio": np.nan})
    else:
        reg = linregress(bench - rf, ex)
        active = r - bench
        m.update({"Alpha (annualized)": 12 * reg.intercept,
                  "t-stat of alpha": reg.intercept / reg.intercept_stderr,
                  "Beta (not annualized)": reg.slope,
                  "Tracking error (annualized)": np.sqrt(12) * active.std(),
                  "Information ratio": 12 * active.mean() / (np.sqrt(12) * active.std())})
    return m


def results_table(perf):
    """The four columns of the notebook's Step 6e table: the gross fund against the gross
    benchmark, the net fund against the net benchmark."""
    return pd.DataFrame({
        "Fund (gross)": measures(perf["fund"], perf["benchmark"], perf["rf"]),
        "Fund (net of costs)": measures(perf["fund_net"], perf["benchmark_net"], perf["rf"]),
        "Benchmark": measures(perf["benchmark"], perf["benchmark"], perf["rf"], is_benchmark=True),
        "Benchmark (net of costs)": measures(perf["benchmark_net"], perf["benchmark_net"],
                                             perf["rf"], is_benchmark=True)})


PCT_ROWS = ["Annualized average return", "Compound annual return", "Volatility (annualized)",
            "Maximum drawdown", "Alpha (annualized)", "Tracking error (annualized)"]


def format_table(table):
    """Percentages for returns and risk, two decimals for ratios, '–' if not applicable."""
    shown = table.copy().astype(object)
    for row in table.index:
        for col in table.columns:
            v = table.loc[row, col]
            shown.loc[row, col] = "–" if pd.isna(v) else (f"{v:.2%}" if row in PCT_ROWS else f"{v:.2f}")
    return shown


# ---------------------------------------------------------------- Step 6d
def wealth_paths(perf, cols):
    """Value of 1 EUR invested at the first formation date (Step 6d)."""
    start = perf.index[0] - pd.offsets.MonthEnd(1)
    start_row = pd.DataFrame(0.0, index=[start], columns=cols)
    return pd.concat([start_row, perf[cols]]).cumsum().apply(np.exp)


def relative_performance(perf):
    """Fund value relative to the benchmark in %, without and with costs (Step 6d, lower panel)."""
    w = wealth_paths(perf, ["fund", "fund_net", "benchmark", "benchmark_net"])
    return pd.DataFrame({"Without costs": w["fund"] / w["benchmark"] - 1,
                         "With costs": w["fund_net"] / w["benchmark_net"] - 1}) * 100


# ---------------------------------------------------------------- Step 6f
PERIOD_COLS = ["fund gross (%)", "fund net (%)", "benchmark gross (%)", "benchmark net (%)"]


def period_table(perf, groups):
    """Compound return per period plus the full sample, with the difference before and
    after costs in percentage points (Step 6f)."""
    rets = perf[["fund", "fund_net", "benchmark", "benchmark_net"]]
    dates = rets.index.to_series()
    per = np.exp(rets.groupby(groups).sum()) - 1
    per.index = [f"{a:%b %Y} – {b:%b %Y}" for a, b in
                 zip(dates.groupby(groups).min(), dates.groupby(groups).max())]
    per["months"] = rets.groupby(groups).size().values
    per.loc["Full sample"] = list(np.exp(rets.sum()) - 1) + [len(rets)]
    for col in rets.columns:
        per[col] = per[col] * 100
    per["diff no costs (pp)"] = per["fund"] - per["benchmark"]
    per["diff with costs (pp)"] = per["fund_net"] - per["benchmark_net"]
    per["months"] = per["months"].astype(int)
    per = per.rename(columns={"fund": "fund gross (%)", "fund_net": "fund net (%)",
                              "benchmark": "benchmark gross (%)",
                              "benchmark_net": "benchmark net (%)"})
    return per[["months"] + PERIOD_COLS + ["diff no costs (pp)", "diff with costs (pp)"]].round(2)


def holding_years(index):
    """July to June: Jul 2023 - Jun 2024 -> 2023, ..."""
    return (index - pd.DateOffset(months=6)).year


# ---------------------------------------------------------------- Step 6h
def exposure(latest, sectors, col):
    """Benchmark and fund weights of the latest portfolio added up by sector or country (Step 6h)."""
    d = latest.copy()
    d[col] = d["ticker"].map(sectors[col]).fillna("Unknown")
    t = d.groupby(col)[["w_index", "w_fund"]].sum() * 100
    t["difference (pp)"] = t["w_fund"] - t["w_index"]
    t.columns = ["Benchmark (%)", "Fund (%)", "Difference (pp)"]
    t = t.sort_values("Fund (%)", ascending=False)
    t.loc["Total"] = t.sum()
    return t.round(2)


# ---------------------------------------------------------------- Step 6i
def single_factor_table(inputs, ret, perf, tilt=0.005, value_cut=0.30):
    """Size-only and value-only funds next to the combined fund, gross of costs (Step 6i).

    As in the notebook's run_fund, the weights are the index weights plus the tilt,
    without clipping negative weights.
    """
    sd = form_portfolios(inputs, tilt=0.0, value_cut=value_cut)    # scores and index weights
    cols = {}
    for name, use_size, use_value in [("Size only", 1, 0), ("Value only", 0, 1),
                                      ("Size + value (gross)", 1, 1)]:
        sd["w_single"] = sd["w_index"] + tilt * (use_size * sd["smb"] + use_value * sd["hml"])
        r = holding_returns(sd, ret, "w_single").reindex(perf.index)
        cols[name] = measures(r, perf["benchmark"], perf["rf"])
    cols["Benchmark"] = measures(perf["benchmark"], perf["benchmark"], perf["rf"], is_benchmark=True)
    return pd.DataFrame(cols)
