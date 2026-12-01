# Step 9 · Export the data for the Streamlit app
# Saves the inputs the app needs (from Steps 2, 4, 5b, 5d and 6h) as small CSV files in a
# folder called data, zips it and downloads it. Upload the data folder to the GitHub
# repository; the app then shows exactly the numbers of this notebook run.
# Run this cell after Run all (it needs stock_df, ret, perf, dropped, sector_of, country_of).
import os, shutil
os.makedirs('data', exist_ok=True)

# Step 4: market caps and book equity of every June portfolio
stock_df[['date', 'ticker', 'me_june', 'me_dec', 'book_equity_eur']].to_csv(
    'data/formation_inputs.csv', index=False)
# Step 2: monthly log returns in EUR, dividends included
ret[sorted(stock_df['ticker'].unique())].to_csv('data/monthly_returns.csv')
# Steps 5b and 5d: official index without and with dividends (SXRT.DE), risk-free rate
perf[['official', 'official_tr', 'rf']].to_csv('data/official_and_rf.csv')
# Step 4: members left out of the June portfolios, with the reason
pd.DataFrame(dropped, columns=['june', 'ticker', 'reason']).to_csv('data/left_out.csv', index=False)
# Step 6h: sector (Yahoo Finance) and listing country of every stock ever held
tickers = sorted(stock_df['ticker'].unique())
for t in tickers:
    if t not in sector_of:
        try:
            sector_of[t] = yf.Ticker(t).info.get('sector', 'Unknown')
        except Exception:
            sector_of[t] = 'Unknown'
pd.DataFrame({'ticker': tickers,
              'sector': [sector_of[t] for t in tickers],
              'country': [country_of(t) for t in tickers]}).to_csv('data/sectors.csv', index=False)

shutil.make_archive('app_data', 'zip', root_dir='.', base_dir='data')
print("Saved:", sorted(os.listdir('data')))
try:
    from google.colab import files
    files.download('app_data.zip')
except ImportError:
    print("Not in Colab: app_data.zip is in the working folder")
