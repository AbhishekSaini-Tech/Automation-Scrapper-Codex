"""Example configuration for AutomationScrapper.

This defines the companies/boards you want to scrape for each platform.

NOTE: Most of these platforms are multi-tenant and do not expose a global search API.
To scrape "QA Engineer" jobs, you must declare which companies (or accounts) you want to scrape.

Copy this file to `config.py` and update the lists to match the companies you care about.
"""

# By default we look for these terms (case-insensitive substring match).
# The scraper will return jobs where any of these keywords appear in the title or description.
QUERIES = [
    "software engineer in test",
    "sdet",
    "qa engineer",
    "quality engineer",
    "test engineer",
    "qa automation",
]

# How query matching should work: "any" (default) matches if any keyword appears.
# "all" requires every keyword to appear (in title or description).
MATCH_MODE = "any"

# Scraper rate limiting (seconds between requests). Raise if APIs rate-limit you.
REQUEST_DELAY = 0.5
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0

# Local state file used to remember previously-seen jobs.
STATE_FILE = ".job_state.json"

# Email alert settings. Set enabled=True and fill in SMTP info to get alerts for new jobs.
EMAIL_ALERT = {
    "enabled": False,
    "smtp_host": "smtp.gmail.com",
    "smtp_port": 587,
    "use_tls": True,
    "username": "",
    "password": "",
    "from": "",
    "to": [""],
}

# Greenhouse uses a company board slug (e.g. "stripe", "okta", "dropbox").
# Add more companies that use Greenhouse (e.g., "airbnb", "spotify", "pinterest").
GREENHOUSE_COMPANIES = [
    "stripe",
    "okta",
    "dropbox",
    # "airbnb",
    # "spotify",
    # "pinterest",
]

# Lever uses a company slug (e.g. "lever" for Lever itself, "reddit" etc.)
# Add more Lever companies (e.g., "reddit", "doordash").
LEVER_COMPANIES = [
    "lever",
    # "reddit",
    # "doordash",
]

# SmartRecruiters is usually hosted on careers.smartrecruiters.com.
# Provide a list of (company name, careers page URL) tuples.
SMARTRECRUITERS_BOARDS = [
    # ("Company Name", "https://careers.smartrecruiters.com/CompanySlug"),
]

# Workday, Ashby, Rippling and BambooHR are usually hosted per company.
# For these platforms you typically need to know the company-specific careers URL.
# We store a list of (company, careers_url) tuples.
WORKDAY_BOARDS = [
    # ("Company Name", "https://companyname.wd5.myworkdayjobs.com/..."),
]

ASHBY_BOARDS = [
    # ("Company Name", "https://app.ashbyhq.com/careers/..."),
]

RIPPLING_BOARDS = [
    # ("Company Name", "https://www.rippling.com/careers/..."),
]

BAMBOOHR_BOARDS = [
    # ("Company Name", "https://companyname.bamboohr.com/jobs"),
]
