"""AutomationScrapper

Scrape job postings for "QA Engineer" (or other query) from several job board platforms
and export them to CSV.

This script is designed as a starting point. Many of the platforms (Greenhouse, Lever,
Workday, etc.) are multi-tenant and require knowing the company-specific board / slug.
Use `Src/config_template.py` as a starting point to configure which accounts to scrape.

Usage:
  python AutomationScrapper.py scrape --out jobs.csv
  python AutomationScrapper.py scrape --query "QA Engineer" --out jobs.csv --platforms greenhouse lever

To run the UI dashboard (Streamlit):
  streamlit run Src/dashboard.py -- --csv jobs.csv
"""

import argparse
import csv
import json
import logging
import smtplib
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

import requests

# Attempt to load a user config; fall back to template.
try:
    import config  # type: ignore
except ImportError:  # pragma: no cover
    import config_template as config  # type: ignore

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


@dataclass
class JobRecord:
    platform: str
    company: str
    title: str
    location: Optional[str]
    post_date: Optional[str]
    apply_url: str

    def as_dict(self) -> Dict[str, str]:
        return {
            "platform": self.platform,
            "company": self.company,
            "title": self.title,
            "location": self.location or "",
            "post_date": self.post_date or "",
            "apply_url": self.apply_url,
        }


def normalize_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return " ".join(value.split()).strip().lower()


def matches_queries(text: str, queries: List[str], mode: str = "any") -> bool:
    """Return whether the text matches the list of queries.

    Modes:
      - any: returns True if any of the queries is present
      - all: returns True only if all queries are present
    """

    if not queries:
        return True

    normalized = normalize_text(text)
    checks = [normalize_text(q) in normalized for q in queries if q]

    if not checks:
        return True

    if mode == "all":
        return all(checks)
    return any(checks)


def make_job_key(job: JobRecord) -> str:
    """Create a stable unique key for a job record."""

    return json.dumps([job.platform, job.company, job.title, job.apply_url], ensure_ascii=False)


def load_known_jobs(path: str) -> Set[str]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data or [])
    except FileNotFoundError:
        return set()
    except Exception:
        return set()


def save_known_jobs(path: str, keys: Set[str]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(sorted(keys), f, ensure_ascii=False, indent=2)


def send_email(subject: str, body: str) -> None:
    cfg = getattr(config, "EMAIL_ALERT", {})
    if not cfg.get("enabled"):
        return

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("from")
    msg["To"] = ", ".join(cfg.get("to", []))
    msg.set_content(body)

    host = cfg.get("smtp_host")
    port = cfg.get("smtp_port")
    username = cfg.get("username")
    password = cfg.get("password")
    use_tls = cfg.get("use_tls", True)

    if not host or not port or not username or not password:
        logger.warning("Email alert is enabled but SMTP configuration is incomplete.")
        return

    try:
        if use_tls:
            server = smtplib.SMTP(host, port, timeout=30)
            server.starttls()
        else:
            server = smtplib.SMTP_SSL(host, port, timeout=30)

        server.login(username, password)
        server.send_message(msg)
        server.quit()
        logger.info("Email alert sent to %s", msg["To"])
    except Exception as ex:
        logger.warning("Failed to send email alert: %s", ex)


def scrape_greenhouse(
    companies: Iterable[str], queries: List[str], match_mode: str = "any", limit_per_company: int = 200, delay: float = 0.5
) -> List[JobRecord]:
    """Scrape Greenhouse job postings for the given companies.

    Greenhouse exposes a public JSON API for each company board:
        https://boards-api.greenhouse.io/v1/boards/{company}/jobs

    The API returns a list of jobs (without pagination), so we filter by the query terms.
    """

    results: List[JobRecord] = []
    # The Greenhouse job board API can be queried with or without `content=true`.
    # The bare endpoint is:
    #   https://boards-api.greenhouse.io/v1/boards/{company}/jobs
    # Adding `content=true` will include the full job description in the response.
    base = "https://boards-api.greenhouse.io/v1/boards/{company}/jobs"

    def get_url(url: str) -> Optional[dict]:
        tries = 0
        delay_seconds = delay
        while tries < getattr(config, "MAX_RETRIES", 3):
            tries += 1
            try:
                r = requests.get(url, timeout=20)
                if r.status_code in (429, 503):
                    logger.debug("Rate limited (%s), sleeping %s seconds", r.status_code, delay_seconds)
                    time.sleep(delay_seconds)
                    delay_seconds *= getattr(config, "BACKOFF_FACTOR", 2.0)
                    continue
                r.raise_for_status()
                return r.json()
            except Exception as ex:  # pragma: no cover
                logger.debug("Greenhouse: attempt %s failed for %s: %s", tries, url, ex)
                time.sleep(delay_seconds)
                delay_seconds *= getattr(config, "BACKOFF_FACTOR", 2.0)
        logger.warning("Greenhouse: failed to fetch %s after %s retries", url, tries)
        return None

    for company in companies:
        url = base.format(company=company)
        logger.info("Greenhouse: fetching %s", url)
        payload = get_url(url)
        jobs = payload.get("jobs") if isinstance(payload, dict) else []

        count = 0
        for job in jobs:
            if count >= limit_per_company:
                break

            title = job.get("title") or ""
            location = job.get("location") or ""
            absolute_url = job.get("absolute_url") or ""
            post_date = job.get("updated_at") or job.get("created_at") or ""

            if not title:
                continue

            if queries and not (matches_queries(title, queries, match_mode) or matches_queries(job.get("content", ""), queries, match_mode)):
                continue

            results.append(
                JobRecord(
                    platform="greenhouse",
                    company=company,
                    title=title,
                    location=location,
                    post_date=post_date,
                    apply_url=absolute_url,
                )
            )
            count += 1

        # Rate limiting to avoid hitting API too fast.
        time.sleep(delay)

    return results


def scrape_lever(
    companies: Iterable[str], queries: List[str], match_mode: str = "any", limit_per_company: int = 200, delay: float = 0.5
) -> List[JobRecord]:
    """Scrape Lever job postings for the given companies.

    Lever provides a public JSON endpoint per company:
      https://api.lever.co/v0/postings/{company}

    It returns a list of postings and includes an "applyUrl" property.
    """

    results: List[JobRecord] = []
    base = "https://api.lever.co/v0/postings/{company}"

    def get_url(url: str) -> Optional[list]:
        tries = 0
        delay_seconds = delay
        while tries < getattr(config, "MAX_RETRIES", 3):
            tries += 1
            try:
                r = requests.get(url, timeout=20)
                if r.status_code in (429, 503):
                    logger.debug("Rate limited (%s), sleeping %s seconds", r.status_code, delay_seconds)
                    time.sleep(delay_seconds)
                    delay_seconds *= getattr(config, "BACKOFF_FACTOR", 2.0)
                    continue
                r.raise_for_status()
                return r.json() or []
            except Exception as ex:  # pragma: no cover
                logger.debug("Lever: attempt %s failed for %s: %s", tries, url, ex)
                time.sleep(delay_seconds)
                delay_seconds *= getattr(config, "BACKOFF_FACTOR", 2.0)
        logger.warning("Lever: failed to fetch %s after %s retries", url, tries)
        return []

    for company in companies:
        url = base.format(company=company)
        logger.info("Lever: fetching %s", url)
        postings = get_url(url)

        count = 0
        for p in postings:
            if count >= limit_per_company:
                break

            title = p.get("title") or ""
            location = p.get("categories", {}).get("location") if isinstance(p.get("categories"), dict) else None
            apply_url = p.get("applyUrl") or p.get("hostedUrl") or p.get("id") or ""
            post_date = p.get("createdAt") or p.get("updatedAt") or ""

            if not title:
                continue

            if queries and not (matches_queries(title, queries, match_mode) or matches_queries(p.get("description", ""), queries, match_mode)):
                continue

            results.append(
                JobRecord(
                    platform="lever",
                    company=company,
                    title=title,
                    location=location,
                    post_date=post_date,
                    apply_url=apply_url,
                )
            )
            count += 1

        time.sleep(delay)

    return results


def scrape_smartrecruiters(
    boards: Iterable[Tuple[str, str]], queries: List[str], match_mode: str = "any", limit_per_board: int = 200, delay: float = 0.5
) -> List[JobRecord]:
    """Scrape SmartRecruiters career pages.

    SmartRecruiters typically hosts company careers pages at:
      https://careers.smartrecruiters.com/{company}

    This is a best-effort HTML scrape and may miss jobs that are rendered via JS.
    """

    results: List[JobRecord] = []
    for company, url in boards:
        results.extend(scrape_generic_url(url, queries, company, platform="smartrecruiters", match_mode=match_mode, limit=limit_per_board, delay=delay))
    return results


def scrape_generic_url(
    url: str,
    queries: List[str],
    company: str,
    platform: str,
    match_mode: str = "any",
    limit: int = 100,
    delay: float = 0.5,
) -> List[JobRecord]:
    """Generic scraper to fetch an HTML page and try to extract job link/title pairs.

    This is a best-effort function that works for simple, static pages.
    It may not work on JS-heavy sites (e.g., Workday, Ashby, Rippling).
    """

    from bs4 import BeautifulSoup  # type: ignore

    results: List[JobRecord] = []
    try:
        logger.info("%s: fetching %s", platform, url)
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        }
        r = requests.get(url, timeout=30, headers=headers)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")

        # First, try to extract structured JobPosting data from Schema.org JSON-LD.
        # This frequently exists on modern career pages and can contain clean title/apply links.
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                payload = script.string
                if not payload:
                    continue
                data = json.loads(payload)
            except Exception:
                continue

            # Handle both single JobPosting and arrays of JobPostings
            job_postings = [data] if isinstance(data, dict) else data if isinstance(data, list) else []
            for job_data in job_postings:
                if isinstance(job_data, dict) and job_data.get("@type") == "JobPosting":
                    title = job_data.get("title") or ""
                    href = job_data.get("url") or job_data.get("applyLocation", {}).get("url") or ""
                    if href and href.startswith("/"):
                        from urllib.parse import urljoin
                        href = urljoin(url, href)

                    if title and href and (not queries or matches_queries(title, queries, match_mode)):
                        results.append(
                            JobRecord(
                                platform=platform,
                                company=company,
                                title=title,
                                location=job_data.get("jobLocation", {}).get("address", {}).get("addressLocality"),
                                post_date=job_data.get("datePosted"),
                                apply_url=href,
                            )
                        )

        # Look for job listings in common HTML patterns
        # Pattern 1: Links containing "job", "career", or specific job titles
        job_indicators = ['job', 'career', 'position', 'opening', 'qa', 'test', 'sdet', 'automation']
        anchors = soup.find_all("a", href=True)
        seen = set()

        for a in anchors:
            if len(results) >= limit:
                break

            href = a.get("href") or ""
            text = a.get_text(separator=" ").strip()
            if not text or not href:
                continue

            # Skip if href looks like navigation, email, or external links
            if href.startswith(('mailto:', 'tel:', 'javascript:', '#')) or 'linkedin.com' in href or 'twitter.com' in href:
                continue

            # Normalize href to absolute if possible
            if href.startswith("/"):
                from urllib.parse import urljoin
                href = urljoin(url, href)

            # Look for job-related links
            text_lower = text.lower()
            href_lower = href.lower()

            # Check if this looks like a job link
            is_job_link = (
                any(indicator in text_lower for indicator in job_indicators) or
                any(indicator in href_lower for indicator in ['job', 'career', 'position']) or
                any(term in text_lower for term in ['engineer', 'developer', 'tester', 'qa', 'sdet'])
            )

            if not is_job_link:
                continue

            key = (text.lower(), href)
            if key in seen:
                continue
            seen.add(key)

            if queries and not matches_queries(text, queries, match_mode):
                continue

            results.append(
                JobRecord(
                    platform=platform,
                    company=company,
                    title=text,
                    location=None,
                    post_date=None,
                    apply_url=href,
                )
            )

        # Pattern 2: Look for job listings in data attributes or JSON embedded in HTML
        for script in soup.find_all("script"):
            script_text = script.string
            if not script_text:
                continue

            # Look for JSON data that might contain jobs
            if 'job' in script_text.lower() or 'position' in script_text.lower():
                try:
                    # Try to extract JSON from script tags
                    json_start = script_text.find('{')
                    json_end = script_text.rfind('}') + 1
                    if json_start >= 0 and json_end > json_start:
                        potential_json = script_text[json_start:json_end]
                        data = json.loads(potential_json)

                        # Recursively search for job-like data
                        def extract_jobs_from_dict(d, path=""):
                            if isinstance(d, dict):
                                for key, value in d.items():
                                    current_path = f"{path}.{key}" if path else key
                                    if 'job' in key.lower() and isinstance(value, list):
                                        for job in value:
                                            if isinstance(job, dict):
                                                title = job.get('title') or job.get('name') or job.get('position')
                                                job_url = job.get('url') or job.get('applyUrl') or job.get('link')
                                                if title and job_url and matches_queries(title, queries, match_mode):
                                                    if job_url.startswith('/'):
                                                        job_url = urljoin(url, job_url)
                                                    results.append(
                                                        JobRecord(
                                                            platform=platform,
                                                            company=company,
                                                            title=title,
                                                            location=job.get('location') or job.get('city'),
                                                            post_date=job.get('datePosted') or job.get('posted'),
                                                            apply_url=job_url,
                                                        )
                                                    )
                                    elif isinstance(value, (dict, list)):
                                        extract_jobs_from_dict(value, current_path)
                            elif isinstance(d, list):
                                for item in d:
                                    extract_jobs_from_dict(item, path)

                        extract_jobs_from_dict(data)

                except Exception:
                    continue

        time.sleep(delay)
    except Exception as ex:  # pragma: no cover
        logger.warning("%s: failed to scrape %s: %s", platform, url, ex)

    return results


def save_to_csv(jobs: List[JobRecord], path: str) -> None:
    """Save job records to a CSV file."""

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["platform", "company", "title", "location", "post_date", "apply_url"])
        writer.writeheader()
        for job in sorted(jobs, key=lambda j: (j.platform, j.company, j.title)):
            writer.writerow(job.as_dict())

    logger.info("Wrote %d jobs to %s", len(jobs), path)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="AutomationScrapper")
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="Scrape jobs and write to CSV")
    scrape.add_argument("--out", required=True, help="Output CSV file path")
    scrape.add_argument(
        "--queries",
        nargs="+",
        help=(
            "Search queries (matches any). "
            "Example: --queries \"qa engineer\" sdet\n"
            "If omitted, defaults to values from config."
        ),
    )
    scrape.add_argument(
        "--platforms",
        nargs="+",
        choices=["greenhouse", "lever", "smartrecruiters", "generic"],
        default=["greenhouse", "lever"],
        help="Which platforms to scrape (use 'generic' for manual URLs).",
    )
    scrape.add_argument(
        "--match",
        choices=["any", "all"],
        default=getattr(config, "MATCH_MODE", "any"),
        help="Match strategy for queries: 'any' (default) or 'all'.",
    )
    scrape.add_argument(
        "--delay",
        type=float,
        default=None,
        help="Delay between external requests (seconds). Defaults to config.REQUEST_DELAY.",
    )
    scrape.add_argument("--limit", type=int, default=200, help="Max jobs per company per platform")
    scrape.add_argument("--verbose", action="store_true", help="Enable debug logging")

    return parser.parse_args(argv)


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    queries: List[str] = []
    if args.queries:
        queries = args.queries
    else:
        # Backward-compat: config may have QUERY (str) or QUERIES (list)
        raw = getattr(config, "QUERIES", None)
        if raw is None:
            raw = getattr(config, "QUERY", "QA Engineer")  # type: ignore
        if isinstance(raw, str):
            queries = [raw]
        else:
            queries = list(raw)

    jobs: List[JobRecord] = []

    delay = args.delay if args.delay is not None else getattr(config, "REQUEST_DELAY", 0.5)

    if "greenhouse" in args.platforms:
        jobs.extend(scrape_greenhouse(getattr(config, "GREENHOUSE_COMPANIES", []), queries, match_mode=args.match, limit_per_company=args.limit, delay=delay))

    if "lever" in args.platforms:
        jobs.extend(scrape_lever(getattr(config, "LEVER_COMPANIES", []), queries, match_mode=args.match, limit_per_company=args.limit, delay=delay))

    if "smartrecruiters" in args.platforms:
        jobs.extend(scrape_smartrecruiters(getattr(config, "SMARTRECRUITERS_BOARDS", []), queries, match_mode=args.match, limit_per_board=args.limit, delay=delay))

    if "generic" in args.platforms:
        for company, url in getattr(config, "WORKDAY_BOARDS", []) + getattr(config, "ASHBY_BOARDS", []) + getattr(config, "RIPPLING_BOARDS", []) + getattr(config, "BAMBOOHR_BOARDS", []):
            jobs.extend(scrape_generic_url(url, queries, company, platform="generic", match_mode=args.match, delay=delay))

    if not jobs:
        logger.warning("No jobs found. Check that your config lists are populated and that the query is correct.")

    # Persist job state (so we can alert on new postings next time).
    state_file = getattr(config, "STATE_FILE", ".job_state.json")
    known = load_known_jobs(state_file)
    current_keys = {make_job_key(j) for j in jobs}
    new_keys = current_keys - known
    new_jobs = [j for j in jobs if make_job_key(j) in new_keys]

    if new_jobs:
        logger.info("Found %s new jobs", len(new_jobs))
        alert_cfg = getattr(config, "EMAIL_ALERT", {})
        if alert_cfg.get("enabled"):
            body_lines = [
                f"New job: {j.title} @ {j.company} ({j.platform})\n{j.apply_url}\n" for j in new_jobs[:50]
            ]
            body = "\n".join(body_lines)
            send_email("New jobs found", body)

    save_known_jobs(state_file, current_keys)

    save_to_csv(jobs, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
