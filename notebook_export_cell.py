# Step 8 · Export the data for the Streamlit app
# Saves the inputs the app needs (from Steps 2, 4 and 5b) as three small CSV files
# in a folder called data, zips it and downloads it. Upload the data folder to the
# GitHub repository; the app then shows exactly the numbers of this notebook run.
import os, shutil
os.makedirs('data', exist_ok=True)
stock_df[['date', 'ticker', 'me_june', 'me_dec', 'book_equity_eur']].to_csv(
    'data/formation_inputs.csv', index=False)
ret[sorted(stock_df['ticker'].unique())].to_csv('data/monthly_returns.csv')
perf[['official', 'rf']].to_csv('data/official_and_rf.csv')
shutil.make_archive('app_data', 'zip', root_dir='.', base_dir='data')
print("Saved:", os.listdir('data'))
try:
    from google.colab import files
    files.download('app_data.zip')
except ImportError:
    print("Not in Colab: app_data.zip is in the working folder")
