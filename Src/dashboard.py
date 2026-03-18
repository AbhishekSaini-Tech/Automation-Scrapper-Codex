"""Streamlit dashboard to view scraped jobs."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import List

import pandas as pd
import streamlit as st


def load_jobs(csv_path: str) -> pd.DataFrame:
    path = Path(csv_path)
    if not path.exists():
        st.error(f"CSV file not found: {csv_path}")
        return pd.DataFrame()

    df = pd.read_csv(path)
    return df


def main(argv: List[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="dashboard")
    parser.add_argument("--csv", default="jobs.csv", help="Path to jobs CSV file")
    args = parser.parse_args(argv)

    st.set_page_config(page_title="Job Scraper Dashboard", layout="wide")

    st.title("Job Scraper Dashboard")

    df = load_jobs(args.csv)
    if df.empty:
        st.warning("No data loaded. Run the scraper first.")
        return

    # Refresh controls
    st.sidebar.header("Refresh")
    if st.sidebar.button("Refresh now"):
        st.rerun()

    st.sidebar.markdown("*Tip: refresh the browser page to reload from disk.*")

    st.sidebar.header("Filters")
    platforms = sorted(df["platform"].dropna().unique())
    selected_platforms = st.sidebar.multiselect("Platform", platforms, default=platforms)

    companies = sorted(df["company"].dropna().unique())
    selected_companies = st.sidebar.multiselect("Company", companies, default=companies)

    query = st.sidebar.text_input("Text filter", "")

    filtered = df[df["platform"].isin(selected_platforms) & df["company"].isin(selected_companies)]

    if query:
        q = query.lower().strip()
        filtered = filtered[filtered.apply(lambda r: q in str(r["title"]).lower() or q in str(r["company"]).lower(), axis=1)]

    # Summary metrics
    st.markdown("### Summary")
    col1, col2, col3 = st.columns(3)
    col1.metric("Total jobs", len(filtered))
    col2.metric("Platforms", len(filtered["platform"].unique()))
    col3.metric("Companies", len(filtered["company"].unique()))

    st.markdown("---")
    st.write(f"Showing {len(filtered)} jobs")

    st.dataframe(filtered.sort_values(["platform", "company", "title"]).reset_index(drop=True))

    st.markdown("---")
    st.subheader("Export")
    st.write("Download the filtered results:")
    st.download_button("Download CSV", filtered.to_csv(index=False).encode("utf-8"), "jobs_filtered.csv", "text/csv")


if __name__ == "__main__":
    main(None)
