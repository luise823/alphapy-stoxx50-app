"""Alphapy EURO STOXX 50 FF3 Enhanced: interactive backtest.

Run locally with:  streamlit run app.py
All calculations are in strategy.py and follow notebook_v3.ipynb step by step.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import strategy as S

st.set_page_config(page_title="Alphapy EURO STOXX 50 FF3 Enhanced", layout="wide")
st.title("Alphapy EURO STOXX 50 FF3 Enhanced")
st.caption("Each June the EURO STOXX 50 members are scored on size and value (Fama-French timing) "
           "and their market-cap weights are tilted by a fixed amount per score. Change the "
           "assumptions on the left to see how performance against the benchmark changes. "
           "Academic exercise, not investment advice.")


@st.cache_data
def load():
    return S.load_data()


try:
    inputs, ret, extra = load()
except FileNotFoundError:
    st.error("Data files not found. Run the export cell at the end of the notebook and upload the "
             "`data` folder (three CSV files) to the repository. See README.md.")
    st.stop()

# ---------------------------------------------------------------- inputs
with st.sidebar:
    st.header("Strategy")
    tilt_pp = st.slider("Tilt per factor score (percentage points)", 0.0, 1.5, 0.5, 0.1,
                        help="Weight added for each +1 score and removed for each -1 score. "
                             "Notebook: 0.5 pp.")
    value_cut = st.slider("Value / growth cut-off", 0.10, 0.50, 0.30, 0.05,
                          help="Share of stocks classed as value (top book-to-market) and as "
                               "growth (bottom). Notebook: 30%, as in Fama-French.")
    factors = st.radio("Factors used", ["Size and value", "Size only", "Value only"])
    st.header("Costs")
    tc_bps = st.slider("Transaction cost (bps per unit of turnover)", 0, 100, 20, 5,
                       help="Deducted in the first month after each June rebalance. Notebook: 20 bps.")
    fund_fee = st.slider("Fund management fee (% a year)", 0.00, 1.00, 0.00, 0.05,
                         help="Not in the notebook (0%). Deducted evenly every month.")
    st.header("Benchmark")
    bench_costs = st.checkbox("Apply the same transaction costs to the benchmark", value=False,
                              help="The benchmark also trades each June when index members change.")
    bench_fee = st.slider("Benchmark ETF fee (% a year)", 0.00, 0.50, 0.00, 0.05,
                          help="Cost of holding the index through an ETF. Notebook: 0%.")
    show_official = st.checkbox("Show official EURO STOXX 50 (price index, no dividends)", value=True)

use_size = factors in ("Size and value", "Size only")
use_value = factors in ("Size and value", "Value only")
perf, stock_df, info = S.run_backtest(
    inputs, ret, extra, tilt=tilt_pp / 100, value_cut=value_cut, use_size=use_size,
    use_value=use_value, tc_rate=tc_bps / 10000, fund_fee=fund_fee / 100,
    bench_costs=bench_costs, bench_fee=bench_fee / 100)

bench_net_on = bench_costs or bench_fee > 0
bench_col = "benchmark_net" if bench_net_on else "benchmark"
if info["clipped"]:
    st.warning(f"At this tilt {info['clipped']} fund weights would be negative. They are set to 0 "
               "and the other weights are scaled up, so the tilts no longer sum to zero.")

# ---------------------------------------------------------------- headline numbers
table = pd.DataFrame({
    "Fund (gross)": S.measures(perf["fund"], perf[bench_col], perf["rf"]),
    "Fund (net of costs)": S.measures(perf["fund_net"], perf[bench_col], perf["rf"]),
    "Benchmark" + (" (net)" if bench_net_on else ""):
        S.measures(perf[bench_col], perf[bench_col], perf["rf"], is_benchmark=True)})
net = table["Fund (net of costs)"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Compound annual return, fund net", f"{net['Compound annual return']:.2%}",
          f"{(net['Compound annual return'] - table.iloc[:, 2]['Compound annual return']) * 100:+.2f} pp vs benchmark")
c2.metric("Sharpe ratio, fund net", f"{net['Sharpe ratio']:.2f}",
          f"{net['Sharpe ratio'] - table.iloc[:, 2]['Sharpe ratio']:+.2f} vs benchmark")
c3.metric("Alpha (annualized)", f"{net['Alpha (annualized)']:.2%}", f"t-stat {net['t-stat of alpha']:.2f}",
          delta_color="off")
c4.metric("Information ratio", f"{net['Information ratio']:.2f}",
          f"tracking error {net['Tracking error (annualized)']:.2%}", delta_color="off")

# ---------------------------------------------------------------- cumulative chart
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
series = [("fund", "Fund (gross)", BLUE, "solid"),
          ("fund_net", "Fund (net of costs)", BLUE, "dash"),
          ("benchmark", "Benchmark (market-cap index, dividends included)", ORANGE, "solid")]
if bench_net_on:
    series.append(("benchmark_net", "Benchmark (net of costs)", ORANGE, "dash"))
if show_official:
    series.append(("official", "EURO STOXX 50 (price index)", AQUA, "dot"))
wealth = S.wealth_paths(perf, [s[0] for s in series])

fig = go.Figure()
for col, name, color, dash in series:
    fig.add_trace(go.Scatter(x=wealth.index, y=wealth[col], name=name, mode="lines",
                             line=dict(color=color, width=2, dash=dash),
                             hovertemplate="%{y:.3f}"))
fig.add_hline(y=1, line_width=1, line_color="#9c9c9c")
fig.update_layout(title=f"Growth of 1 EUR invested on {wealth.index[0]:%d %B %Y}",
                  yaxis_title="value of 1 EUR invested", hovermode="x unified",
                  legend=dict(orientation="h", y=-0.15), height=480,
                  margin=dict(l=10, r=10, t=50, b=10))
fig.update_xaxes(showgrid=False)
fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)")
st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------- tables
st.subheader("Performance measures")
st.dataframe(S.format_table(table), width="stretch")
st.caption(f"Sample: {perf.index[0]:%b %Y} to {perf.index[-1]:%b %Y} ({len(perf)} months), monthly "
           "log returns. Annualized average return = 12 × mean monthly return; volatility, tracking "
           "error, Sharpe and information ratios annualized with √12; Sharpe uses excess returns over "
           "€STR. Alpha and beta from a regression of fund excess returns on benchmark excess returns; "
           "beta is not annualized. Maximum drawdown from month-end values.")

left, right = st.columns(2)
with left:
    st.subheader("Returns per holding year")
    holding_year = (perf.index - pd.DateOffset(months=6)).year
    per = S.period_table(perf, "fund_net", bench_col, holding_year)
    per = per.rename(columns={"fund": "fund gross (%)", "fund_net": "fund net (%)",
                              bench_col: "benchmark (%)"})
    st.dataframe(per[["months", "fund gross (%)", "fund net (%)", "benchmark (%)",
                      "difference (pp)"]].round(2), width="stretch")
    st.caption("Each row is one June portfolio held July to June. Difference = fund net minus benchmark.")
with right:
    st.subheader("Turnover at each June rebalance")
    to = pd.DataFrame({"fund (%)": pd.Series(info["turnover_fund"]) * 100,
                       "benchmark (%)": pd.Series(info["turnover_benchmark"]) * 100})
    to.index = [f"June {pd.Timestamp(d).year}" for d in to.index]
    st.dataframe(to.round(1), width="stretch")
    st.caption("One-way turnover. The first June is the initial purchase (100%).")

st.subheader("Holdings of the latest portfolio")
last = stock_df["date"].max()
h = stock_df[stock_df["date"] == last][["ticker", "size_class", "value_class", "w_index", "tilt", "w_fund"]].copy()
for c in ["w_index", "tilt", "w_fund"]:
    h[c] = (h[c] * 100).round(2)
h.columns = ["Ticker", "Size", "Value", "Benchmark weight (%)", "Tilt (pp)", "Fund weight (%)"]
st.dataframe(h.sort_values("Fund weight (%)", ascending=False), hide_index=True, width="stretch")
st.caption(f"Formed on {pd.Timestamp(last):%d %B %Y}. Only members with complete data are included.")

with st.expander("Data and method"):
    st.markdown(
        "- **Universe:** EURO STOXX 50 members at each June (rebuilt from STOXX announcements, no survivorship bias).\n"
        "- **Prices:** Yahoo Finance, month-end, dividend-adjusted, converted to EUR with FRED exchange rates.\n"
        "- **Book equity:** Yahoo Finance annual balance sheets, treated as public 4 months after fiscal year-end.\n"
        "- **Risk-free rate:** €STR from FRED.\n"
        "- **Rebalancing:** once a year at the end of June; weights drift with prices in between.\n"
        "- The data are a snapshot exported from our notebook, so the app shows the same numbers as the notebook.")
