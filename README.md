# Solar payback dashboard

A static page (`index.html`) that charts monthly solar generation, bills and savings, and projects when
the system pays for itself. Data lives in `data/`:

- `data/solar.csv` is refreshed weekly by the GitHub Actions workflow from the public Google Sheet.
- `data/weather.csv` is refreshed weekly from [Open-Meteo](https://open-meteo.com/) (free, no key) for the
  rounded location in the workflow's `WEATHER_LAT`/`WEATHER_LON`. If the download fails, the old file is kept
  and the site still deploys; the page hides the weather section if the file is missing.
- `data/project.csv` holds the fixed project numbers and assumptions. Edit by hand if they change:
  - `system_cost`, `tax_credit`, `grant`: dollars (system cost includes the May 2025 expansion).
  - `expanded`: month the system was expanded (`YYYY-MM`), marked on the charts.
  - `lifetime_years`, `degradation`: used for the lifetime savings estimate (0.005 = 0.5% less output a year).

## Set up

1. Create a GitHub repo and push these files to `main`.
2. Settings > Pages > Build and deployment > Source: **GitHub Actions**.
3. Actions tab > "Refresh data and deploy" > Run workflow (or wait for Monday).
4. The site appears at `https://<user>.github.io/<repo>/`.

Notes:
- The Google Sheet must stay shared as "anyone with the link can view".
- GitHub Pages is free for public repos only. The page and data will be public.
- The workflow expects the sheet layout: header row with "Bill Date" in column A, then
  Generated, Consumed, Net, Total Cost, Amount Saved, Days, Overgeneration Rate, Retail Rate (columns B to I),
  on the first tab. It skips rows with no Generated/Consumed value and fails loudly if the data looks wrong.
- Preview locally: `python3 -m http.server` in this folder, then open http://localhost:8000.
- Test the cleaning script: `python3 scripts/update_data.py raw.csv data/solar.csv`.
- Test the weather script: `WEATHER_LAT=43.3 WEATHER_LON=-88.0 python3 scripts/update_weather.py data/weather.csv`.
