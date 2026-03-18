# Configuration for AutomationScrapper.
# Customize these lists with the companies / career page URLs you want to scrape.

QUERIES = [
    "software engineer in test",
    "sdet",
    "qa engineer",
    "quality engineer",
    "test engineer",
    "qa automation",
]

# Greenhouse companies (board slugs)
GREENHOUSE_COMPANIES = [
    "stripe",
    "okta",
    "dropbox",
    "guidepoint",
    "twilio",
    "mongodb",
    "coinbase",
    "datadog",
    "newrelic",
    "pagerduty",
    "launchdarkly",
    "vercel",
    "replit",
    "supabase",
]

# Lever companies (slugs)
LEVER_COMPANIES = [
    "github",
    "shopify",
    "square",
    "robinhood",
    "coinbase",
    "zoom",
    "slack",
    "figma",
    "notion",
    "datadog",
    "newrelic",
    "pagerduty",
    "auth0",
    "launchdarkly",
    "linear",
]

# SmartRecruiters companies (company name and careers URL)
SMARTRECRUITERS_BOARDS = [
    ("Cisco", "https://jobs.cisco.com"),
    ("Qualcomm", "https://careers.qualcomm.com"),
    ("Broadcom", "https://careers.broadcom.com"),
    ("Intuit", "https://careers.intuit.com"),
    ("PayPal", "https://careers.pypl.com"),
    ("eBay", "https://careers.ebayinc.com"),
    ("Autodesk", "https://careers.autodesk.com"),
    ("Workday", "https://careers.workday.com"),
]

# Workday/Ashby/Rippling/BambooHR: list of (Company Name, careers page URL)
WORKDAY_BOARDS = []

ASHBY_BOARDS = []

RIPPLING_BOARDS = []

BAMBOOHR_BOARDS = []

# Optional rate limiting / retry settings
REQUEST_DELAY = 0.5
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0

# Local state file used to detect new jobs
STATE_FILE = ".job_state.json"

# Email alert settings (set enabled=True and fill SMTP details if you want alerts)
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
