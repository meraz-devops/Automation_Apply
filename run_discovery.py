#!/usr/bin/env python
"""CLI: discover jobs, score them, find emails, and draft applications.

Usage:
    python run_discovery.py            # full run per config.yaml
    python run_discovery.py --limit 5  # process only 5 (quick test)

After it finishes, review + send from the dashboard:
    streamlit run app.py
"""
import argparse

from src import pipeline


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None,
                    help="process at most N jobs (for testing)")
    ap.add_argument("--config", default="config.yaml")
    args = ap.parse_args()

    pipeline.run(config_path=args.config, limit=args.limit)
    print("\nNext: run  ->  streamlit run app.py   to review & send.")


if __name__ == "__main__":
    main()
