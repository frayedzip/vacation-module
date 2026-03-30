# Udaipur Vacation Rental Prospector

This tool scrapes public OTA search results for eight Udaipur localities, filters for small vacation-rental style inventory near Lake Pichola and Fatehsagar, deduplicates the same property across platforms, scores OTA distribution gaps, and exports a ranked prospecting sheet plus a local dashboard so a sales team can prioritize underperforming properties quickly.

## Installation

```bash
cd udaipur-prospector
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install
```

## Configuration

Create a `.env` file in `udaipur-prospector/` and add any optional keys you want to use:

```bash
SERPAPI_KEY=
GOOGLE_MAPS_API_KEY=
SCRAPERAPI_KEY=
PLAYWRIGHT_HEADLESS=true
PLAYWRIGHT_SLOW_MO_MS=0
```

`GOOGLE_MAPS_API_KEY` or `SERPAPI_KEY` enables Google Hotels / Maps enrichment. Without them, the pipeline still runs and logs the skipped Google stage.

## Run

```bash
python main.py
streamlit run dashboard.py
```

`python main.py` runs the full scraping, filtering, deduplication, scoring, and export pipeline. `streamlit run dashboard.py` opens the local review UI for the generated CSV.

## Outputs

- `output/udaipur_prospects.csv`: Flat export of all final prospect records.
- `output/udaipur_prospects.xlsx`: Multi-sheet workbook split by priority tier plus summary stats.
- `output/scrape_log.txt`: Timestamped scrape activity, filters, failures, and kept properties.
- `output/partial_results.json`: Emergency partial save on keyboard interrupt.

## Known Limitations

- OTA markup changes frequently; Booking.com and Airbnb selectors were validated in a live browser session, while MakeMyTrip, Goibibo, and Agoda may intermittently serve redirects, anti-bot markup, or unstable DOM.
- Public scraping may be rate-limited, blocked, or interrupted by CAPTCHA. The tool does not bypass login walls or CAPTCHA and will log failures instead.
- Google Hotels coverage depends on API configuration.
- Room counts are sometimes estimated from listing text or photo volume and may be unverified.

## Extend

To add a new locality, update `TARGET_LOCALITIES` and `LOCALITY_COORDS` in [config.py](/Users/kunalsoni/Development/vacation-module/udaipur-prospector/config.py). To add a new platform, create a new scraper in `scrapers/`, wire it into `build_scrapers()` in [main.py](/Users/kunalsoni/Development/vacation-module/udaipur-prospector/main.py), and update any platform flags or dashboard columns that should include it.
