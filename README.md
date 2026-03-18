# Automation Scrapper

Python tooling to scrape QA-engineer related job listings from multiple ATS platforms and export the results to CSV.

## What it does

- Scrapes **Greenhouse** and **Lever** via their public JSON job APIs
- Supports **SmartRecruiters** + **Workday/Ashby/Rippling/BambooHR** via configurable career page URLs (generic HTML scraping)
- Filters jobs by a list of query keywords (default includes: `software engineer in test`, `sdet`, `qa engineer`, `quality engineer`, `test engineer`, `qa automation`)
- Outputs results to a CSV with these columns:
  - `platform`, `company`, `title`, `location`, `post_date`, `apply_url`
- Provides a **Streamlit dashboard** to browse + download filtered results

## Setup

1. Create a virtual environment (recommended):

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install requirements:

```bash
python3 -m pip install -r requirements.txt
```

3. Copy the config template to `Src/config.py` and customize the company lists.

```bash
cp Src/config_template.py Src/config.py
```

Then edit `Src/config.py` and add the companies/URLs you want to scrape.

## Running the Scraper

Example:

```bash
python3 Src/AutomationScrapper.py scrape --out jobs.csv
```

To override queries (matches any by default):

```bash
python3 Src/AutomationScrapper.py scrape --queries "qa engineer" sdet "qa automation" --out jobs.csv
```

To require **all** query terms to match, use `--match all`:

```bash
python3 Src/AutomationScrapper.py scrape --queries "qa engineer" sdet --match all --out jobs.csv
```

To only run certain platforms:

```bash
python3 Src/AutomationScrapper.py scrape --platforms greenhouse lever --out jobs.csv
```

## Running the Dashboard

```bash
streamlit run Src/dashboard.py -- --csv jobs.csv
```

## Notes

- Many platforms (Workday, Ashby, Rippling, BambooHR, SmartRecruiters) are multi-tenant and do not provide a global job search API.
  You must provide the exact company-specific career page URL in `Src/config.py`.
- For best results, populate the lists in `Src/config.py` with known company board slugs or career URLs.

## Rate limiting

The scraper includes a configurable delay between requests (default 0.5s) and retries with exponential backoff on HTTP 429/503.
You can adjust the behavior in `Src/config.py`:

- `REQUEST_DELAY` — seconds between requests
- `MAX_RETRIES` — number of retry attempts
- `BACKOFF_FACTOR` — exponential backoff multiplier

You can also override the delay on the command line:

```bash
python3 Src/AutomationScrapper.py scrape --delay 1.0 --out jobs.csv
```

## Email alerts for new jobs

The scraper can email you when new jobs are detected.

1) Enable alerts in `Src/config.py` by setting `EMAIL_ALERT["enabled"] = True` and filling in SMTP details.

2) If configured, the scraper will store previously-seen jobs in `STATE_FILE` (default `.job_state.json`) and send an email when new job postings appear.

Example config snippet:

```py
EMAIL_ALERT = {
    "enabled": True,
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "use_tls": True,
    "username": "your.email@example.com",
    "password": "your-email-password",
    "from": "your.email@example.com",
    "to": ["your.email@example.com"],
}
```

---

If you run into issues scraping a particular platform, feel free to share the career page URL and I can help adapt the scraper.
