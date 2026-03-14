# Commodity Quant Dashboard

A Streamlit dashboard for exploring commodity forward curves, buy signals, trend regime, and relative-value context.

The app can run in two modes:

- `Demo`: uses deterministic synthetic data when no database connection is configured
- `Live SQL`: queries a SQL Server warehouse when `DATABASE_URL` is available at runtime

## Features

- Commodity and commodity-group selection from the sidebar
- Forward-curve chart with percentile and signal context
- Buy-signal timeline
- Trend chart with fast, medium, and slow EMAs
- Relative-value percentile chart
- Public-safe fallback behavior when live warehouse access is unavailable

## Project Structure

```text
app.py
commodity_dashboard/
  app.py
  charts.py
  data.py
requirements.txt
```

- `app.py`: thin entry point for Streamlit
- `commodity_dashboard/app.py`: page layout, sidebar, metrics, and tables
- `commodity_dashboard/charts.py`: Plotly chart builders
- `commodity_dashboard/data.py`: repository layer, SQL access, and demo-data fallbacks

## Run Locally

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

## Environment Configuration

The app reads the database connection string from the `DATABASE_URL` environment variable.

- Keep real connection strings out of source control
- Use local environment variables or deployment secrets
- If `DATABASE_URL` is unset, the app runs in demo mode

An example placeholder is provided in [`.env.example`](c:/Users/Curt/Desktop/Projects/AI%20Practice/.env.example).

## Expected Warehouse Objects

The live query path is designed around these warehouse objects:

- `dbo.DIM_SYMBOL_MASTER`
- `dbo.VW_FC_CONTRACT_MONTHLY_PBI`
- `dbo.VW_PERCENTILE_RANK_MODEL`
- `dbo.VW_TREND_MODEL`
- `dbo.FACT_BT_BUY_SIGNALS`
- `dbo.combinedbuysignals`

The repository layer is defensive. If a preferred object is unavailable, the app falls back to alternate queries or demo data.

## Publishing Notes

- `.venv/`, `.env*`, caches, `.dacpac`, and `.sqlproj` files are ignored
- No real database credentials should be committed
- Database access is optional for running the UI locally
