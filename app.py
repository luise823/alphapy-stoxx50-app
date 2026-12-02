"""Alphapy Fund – EURO STOXX 50 FF3 Enhanced: interactive backtest.

Run locally with:  streamlit run app.py
All calculations are in strategy.py and follow notebook_v6.ipynb step by step.
"""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import strategy as S

NAME = "ALPHAPY FUND – EURO STOXX 50 FF3 ENHANCED STRATEGY SYSTEMATIC ETF"
st.set_page_config(page_title=NAME, layout="wide")
st.title(NAME)
st.caption("Each June the EURO STOXX 50 members are scored on size and value (Fama-French timing) "
           "and their market-cap weights are tilted by ±0.5 percentage points per score. Change the "
           "assumptions on the left to see how performance against the benchmark changes. "
           "Academic exercise, not investment advice.")


@st.cache_data
def load():
    return S.load_data()


try:
    inputs, ret, extra, left_out, sectors = load()
except FileNotFoundError:
    st.error("Data files not found. Run the export cell at the end of the notebook (Step 9) and "
             "upload the `data` folder to the repository. See README.md.")
    st.stop()

has_official_tr = "official_tr" in extra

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
    tc_bps = st.slider("Transaction cost (bps per unit of one-way turnover)", 0, 100, 20, 5,
                       help="Deducted in the first month after each June rebalance and on the "
                            "initial purchase. Notebook: 20 bps, a rate for institutional "
                            "investors trading liquid large caps.")
    fund_fee = st.slider("Fund management fee (% a year)", 0.00, 1.00, 0.00, 0.05,
                         help="Ongoing fee of the fund, deducted evenly every month. The notebook "
                              "and the prospectus deduct no fee (0%).")
    st.header("Benchmark")
    bench_costs = st.checkbox("Apply the same transaction costs to the benchmark", value=True,
                              help="The benchmark also trades each June when index members and "
                                   "weights change. Notebook: on.")
    bench_fee = st.slider("Benchmark ETF fee (% a year)", 0.00, 0.50, 0.00, 0.05,
                          help="Cost of holding the index through an ETF. Notebook: 0%.")
    official_opts = (["With dividends (iShares ETF, SXRT.DE)"] if has_official_tr else []) + \
                    ["Price only (^STOXX50E)", "Do not show"]
    official_choice = st.radio("Official EURO STOXX 50 in the chart", official_opts)

use_size = factors in ("Size and value", "Size only")
use_value = factors in ("Size and value", "Value only")
perf, stock_df, info = S.run_backtest(
    inputs, ret, extra, tilt=tilt_pp / 100, value_cut=value_cut, use_size=use_size,
    use_value=use_value, tc_rate=tc_bps / 10000, fund_fee=fund_fee / 100,
    bench_costs=bench_costs, bench_fee=bench_fee / 100)

if info["clipped"]:
    st.warning(f"At this tilt {info['clipped']} fund weights would be negative. They are set to 0 "
               "and the other weights are scaled up, so the tilts no longer sum to zero.")

# ---------------------------------------------------------------- headline numbers
table = S.results_table(perf)
net, bench_net = table["Fund (net of costs)"], table["Benchmark (net of costs)"]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Compound annual return, fund net", f"{net['Compound annual return']:.2%}",
          f"{(net['Compound annual return'] - bench_net['Compound annual return']) * 100:+.2f} pp vs benchmark net")
c2.metric("Sharpe ratio, fund net", f"{net['Sharpe ratio']:.2f}",
          f"{net['Sharpe ratio'] - bench_net['Sharpe ratio']:+.2f} vs benchmark net")
c3.metric("Alpha (annualized), net", f"{net['Alpha (annualized)']:.2%}",
          f"t-stat {net['t-stat of alpha']:.2f}", delta_color="off")
c4.metric("Information ratio, net", f"{net['Information ratio']:.2f}",
          f"tracking error {net['Tracking error (annualized)']:.2%}", delta_color="off")

# ---------------------------------------------------------------- cumulative chart (Step 6d)
BLUE, GREEN, GREY = "#257de0", "#2ca02c", "#7f7f7f"
series = [("fund", "Tilted fund, without costs", BLUE, "solid"),
          ("fund_net", "Tilted fund, with costs", BLUE, "dash"),
          ("benchmark", "Benchmark, without costs", GREEN, "solid"),
          ("benchmark_net", "Benchmark, with costs", GREEN, "dash")]
if official_choice.startswith("With dividends"):
    series.append(("official_tr", "EURO STOXX 50 with dividends (iShares ETF)", GREY, "dot"))
elif official_choice.startswith("Price only"):
    series.append(("official", "EURO STOXX 50, price only (^STOXX50E)", GREY, "dot"))
wealth = S.wealth_paths(perf, [s[0] for s in series])
relative = S.relative_performance(perf)

fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.67, 0.33],
                    vertical_spacing=0.08,
                    subplot_titles=(f"Growth of 1 EUR invested on {wealth.index[0]:%d %B %Y}",
                                    "Cumulative outperformance of the fund over its benchmark (%)"))
for col, name, color, dash in series:
    fig.add_trace(go.Scatter(x=wealth.index, y=wealth[col], name=name, mode="lines",
                             line=dict(color=color, width=2, dash=dash),
                             hovertemplate="%{y:.3f}"), row=1, col=1)
for col, dash in [("Without costs", "solid"), ("With costs", "dash")]:
    fig.add_trace(go.Scatter(x=relative.index, y=relative[col], name=f"Fund vs benchmark, {col.lower()}",
                             mode="lines", line=dict(color=BLUE, width=2, dash=dash),
                             hovertemplate="%{y:+.2f}%"), row=2, col=1)
fig.add_hline(y=1, line_width=1, line_color="#9c9c9c", row=1, col=1)
fig.add_hline(y=0, line_width=1, line_color="#9c9c9c", row=2, col=1)
fig.update_yaxes(title_text="value of 1 EUR", row=1, col=1)
fig.update_yaxes(title_text="outperformance (%)", row=2, col=1)
fig.update_layout(hovermode="x unified", legend=dict(orientation="h", y=-0.12), height=680,
                  margin=dict(l=10, r=10, t=50, b=10))
fig.update_xaxes(showgrid=False)
fig.update_yaxes(gridcolor="rgba(128,128,128,0.2)")
st.plotly_chart(fig, width="stretch")
st.caption("Solid lines without transaction costs, dashed lines with costs. All lines include "
           "dividends unless the price-only index is chosen. Our benchmark trails the official index "
           "because it uses all shares instead of free float, has no 10% cap and updates members only "
           "in June; this affects the fund and the benchmark alike, so the gap between them measures "
           "what the tilts add.")

# ---------------------------------------------------------------- performance table (Step 6e)
st.subheader("Performance measures")
st.dataframe(S.format_table(table), width="stretch")
st.caption(f"Sample: {perf.index[0]:%b %Y} to {perf.index[-1]:%b %Y} ({len(perf)} months), monthly "
           "log returns. Annualized average return = 12 × mean monthly return; compound annual return "
           "= exp(12 × mean) − 1; volatility, tracking error, Sharpe and information ratios annualized "
           "with √12; Sharpe uses excess returns over €STR. Alpha and beta from a regression of fund "
           "excess returns on benchmark excess returns (gross fund on gross benchmark, net fund on net "
           "benchmark); beta is not annualized. Maximum drawdown from the start value of 1, month-end values.")

# ---------------------------------------------------------------- returns per period (Step 6f)
st.subheader("Returns per period")
t_hold, t_cal, t_half = st.tabs(["Per holding year", "Per calendar year", "Per half-year"])
with t_hold:
    st.dataframe(S.period_table(perf, S.holding_years(perf.index)), width="stretch")
    st.caption("Each row is one June portfolio held July to June. The first and last periods can be "
               "shorter than a year (see months).")
with t_cal:
    st.dataframe(S.period_table(perf, perf.index.year), width="stretch")
    st.caption("Calendar years cut the same months differently: calendar 2024 combines the second half "
               "of the first holding year with the first half of the second.")
with t_half:
    half = perf.index.year * 10 + (perf.index.month > 6).astype(int) + 1
    st.dataframe(S.period_table(perf, half), width="stretch")
    st.caption("Shows which half-years make the holding-year and calendar-year views differ.")
st.caption("Compound returns in %. Differences in percentage points: fund minus benchmark before costs, "
           "net fund minus net benchmark after costs. Yearly differences do not add up to the full "
           "sample, because returns compound.")

# ---------------------------------------------------------------- turnover and single factors
left, right = st.columns(2)
with left:
    st.subheader("Turnover at each June rebalance")
    to = pd.DataFrame({"fund (%)": pd.Series(info["turnover_fund"]) * 100,
                       "benchmark (%)": pd.Series(info["turnover_benchmark"]) * 100})
    to.index = [f"June {pd.Timestamp(d).year}" for d in to.index]
    st.dataframe(to.round(1), width="stretch")
    avg = to.iloc[1:].mean()
    st.caption(f"One-way turnover, from the weights drifted over the year to the new target weights. "
               f"The first June is the initial purchase (100%). Average at the later rebalances: fund "
               f"{avg['fund (%)']:.1f}%, benchmark {avg['benchmark (%)']:.1f}%.")
with right:
    st.subheader("Size-only and value-only tilts")
    single = S.single_factor_table(inputs, ret, perf, tilt_pp / 100, value_cut)
    st.dataframe(S.format_table(single), width="stretch")
    st.caption("Same stocks, dates and tilt per score, tilting only by size or only by value. Gross of "
               "costs, against the gross benchmark. Shows which factor drives the result.")

# ---------------------------------------------------------------- holdings and exposure (Steps 6g, 6h)
last = stock_df["date"].max()
latest = stock_df[stock_df["date"] == last].copy()
st.subheader("Holdings of the latest portfolio")
h = latest[["ticker", "size_class", "value_class", "w_index", "tilt", "w_fund"]].copy()
for c in ["w_index", "tilt", "w_fund"]:
    h[c] = (h[c] * 100).round(2)
h.columns = ["Ticker", "Size", "Value", "Benchmark weight (%)", "Tilt (pp)", "Fund weight (%)"]
st.dataframe(h.sort_values("Fund weight (%)", ascending=False), hide_index=True, width="stretch")
st.caption(f"Formed on {pd.Timestamp(last):%d %B %Y}. Only members with complete data are included, so "
           "the benchmark weights add up to 100% over these stocks.")

if sectors is not None:
    st.subheader("Sector and country exposure of the latest portfolio")
    s_col, c_col = st.columns(2)
    with s_col:
        st.dataframe(S.exposure(latest, sectors, "sector"), width="stretch")
    with c_col:
        st.dataframe(S.exposure(latest, sectors, "country"), width="stretch")
    st.caption("Sectors from Yahoo Finance. Country is the listing country from the ticker suffix, "
               "which can differ from the headquarters.")

if left_out is not None and len(left_out):
    st.subheader("Members left out of the June portfolios")
    lo = left_out.rename(columns={"june": "June", "ticker": "Ticker", "reason": "Reason"})
    st.dataframe(lo, hide_index=True, width="stretch")
    st.caption("Members without the data we need are left out; the index weights of the remaining "
               "members are scaled up to 100%.")

with st.expander("Data and method"):
    st.markdown(
        f"- **Universe:** EURO STOXX 50 members at each June, rebuilt from the STOXX components file and "
        "index-change announcements (no survivorship bias).\n"
        f"- **Sample:** portfolios formed each June from {stock_df['date'].min():%Y} to {last:%Y}; monthly "
        f"returns from {perf.index[0]:%B %Y} to {perf.index[-1]:%B %Y}.\n"
        "- **Prices:** Yahoo Finance, month-end, dividend-adjusted (`Adj Close`), converted to EUR with "
        "FRED exchange rates (Linde and CRH in USD, Flutter in GBp).\n"
        "- **Book equity:** Yahoo Finance annual balance sheets, treated as public 4 months after "
        "fiscal year-end (no look-ahead bias).\n"
        "- **Benchmark:** market-cap index of the same stocks with dividends, weighted by total shares "
        "(no free-float adjustment, no 10% cap), members updated in June.\n"
        "- **Official index:** ^STOXX50E (price only) and the iShares Core EURO STOXX 50 UCITS ETF "
        "(SXRT.DE, dividends reinvested after withholding tax, after its 0.10% fee).\n"
        "- **Risk-free rate:** €STR from FRED, monthly average.\n"
        "- **Costs:** by default 20 bps per unit of one-way turnover for the fund and the benchmark; no "
        "management fee, as in the notebook and the prospectus.\n"
        "- **Rebalancing:** once a year at the end of June; weights drift with prices in between.\n"
        "- The data are a snapshot exported from our notebook, so the app shows the same numbers as the notebook.")
