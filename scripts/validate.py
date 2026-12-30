#!/usr/bin/env python3
"""Validate data/accounts.json and data/accounts.csv.

Usage: python3 scripts/validate.py

Checks the JSON schema, handle uniqueness and format, profile and sample-post
URLs, category and total counts, and that the CSV matches the JSON row by row.
Uses only the Python 3 standard library. Exits 1 and lists every problem, or
exits 0.
"""

import csv
import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = ROOT / "data" / "accounts.json"
CSV_PATH = ROOT / "data" / "accounts.csv"

TOP_LEVEL = ("version", "updated_at", "total", "categories", "accounts")
CATEGORY_FIELDS = ("id", "name_zh", "name_en", "count")
REQUIRED_ACCOUNT_FIELDS = (
    "handle",
    "display_name",
    "url",
    "category",
    "language",
    "why_follow",
    "verified_sample_post",
    "verified_at",
    "status",
)
OPTIONAL_ACCOUNT_FIELDS = ("caveat",)
CSV_FIELDS = REQUIRED_ACCOUNT_FIELDS + OPTIONAL_ACCOUNT_FIELDS
LANGUAGES = ("en", "zh")
STATUSES = ("active", "pruned")
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")
PROFILE_RE = re.compile(r"^https://x\.com/([A-Za-z0-9_]{1,15})$")
STATUS_RE = re.compile(r"^https://x\.com/([A-Za-z0-9_]{1,15})/status/([0-9]{5,25})$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SNOWFLAKE_EPOCH_MS = 1288834974657
SHANGHAI = timezone(timedelta(hours=8))
SAMPLE_WINDOW_DAYS = 30

errors = []


def err(msg):
    errors.append(msg)


def parse_date(value, where):
    if not isinstance(value, str) or not DATE_RE.match(value):
        err(f"{where}: expected YYYY-MM-DD, got {value!r}")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        err(f"{where}: invalid date {value!r}")
        return None


def snowflake_date(post_id):
    ms = (int(post_id) >> 22) + SNOWFLAKE_EPOCH_MS
    return datetime.fromtimestamp(ms / 1000, SHANGHAI).date()


def main():
    try:
        data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"data/accounts.json: cannot read: {exc}")
        return 1

    if not isinstance(data, dict):
        print("data/accounts.json: top level must be an object")
        return 1

    missing = [k for k in TOP_LEVEL if k not in data]
    extra = [k for k in data if k not in TOP_LEVEL]
    if missing:
        err(f"data/accounts.json: missing top-level fields: {', '.join(missing)}")
    if extra:
        err(f"data/accounts.json: unexpected top-level fields: {', '.join(extra)}")
    if missing:
        report()
        return 1

    if data["version"] != 1:
        err(f"version: expected 1, got {data['version']!r}")
    updated = parse_date(data["updated_at"], "updated_at")

    categories = data["categories"]
    cat_ids = []
    declared_counts = {}
    if not isinstance(categories, list) or not categories:
        err("categories: must be a non-empty list")
        categories = []
    for i, cat in enumerate(categories):
        where = f"categories[{i}]"
        if not isinstance(cat, dict):
            err(f"{where}: must be an object")
            continue
        miss = [k for k in CATEGORY_FIELDS if k not in cat]
        extra_c = [k for k in cat if k not in CATEGORY_FIELDS]
        if miss:
            err(f"{where}: missing fields: {', '.join(miss)}")
        if extra_c:
            err(f"{where}: unexpected fields: {', '.join(extra_c)}")
        cid = cat.get("id")
        if not isinstance(cid, str) or not re.fullmatch(r"[a-z][a-z0-9_]*", cid or ""):
            err(f"{where}: id must be lowercase snake_case, got {cid!r}")
            continue
        if cid in declared_counts:
            err(f"{where}: duplicate category id {cid}")
        cat_ids.append(cid)
        for name_key in ("name_zh", "name_en"):
            if not isinstance(cat.get(name_key), str) or not cat.get(name_key).strip():
                err(f"{where}: {name_key} must be a non-empty string")
        count = cat.get("count")
        if not isinstance(count, int) or isinstance(count, bool) or count < 0:
            err(f"{where}: count must be a non-negative integer")
        else:
            declared_counts[cid] = count

    accounts = data["accounts"]
    if not isinstance(accounts, list):
        err("accounts: must be a list")
        report()
        return 1

    seen = {}
    actual_counts = Counter()
    active_total = 0
    for i, acc in enumerate(accounts):
        where = f"accounts[{i}]"
        if not isinstance(acc, dict):
            err(f"{where}: must be an object")
            continue
        miss = [k for k in REQUIRED_ACCOUNT_FIELDS if k not in acc]
        extra_a = [k for k in acc if k not in REQUIRED_ACCOUNT_FIELDS + OPTIONAL_ACCOUNT_FIELDS]
        if miss:
            err(f"{where}: missing fields: {', '.join(miss)}")
            continue
        if extra_a:
            err(f"{where}: unexpected fields: {', '.join(extra_a)}")

        handle = acc["handle"]
        label = handle if isinstance(handle, str) else where
        if not isinstance(handle, str) or not HANDLE_RE.match(handle):
            err(f"{where}: invalid handle {handle!r}")
            continue
        key = handle.lower()
        if key in seen:
            err(f"{where}: duplicate handle @{handle} (also accounts[{seen[key]}])")
        else:
            seen[key] = i

        if not isinstance(acc["display_name"], str) or not acc["display_name"].strip():
            err(f"@{label}: display_name must be a non-empty string")

        url = acc["url"]
        m = PROFILE_RE.match(url) if isinstance(url, str) else None
        if not m:
            err(f"@{label}: url must be https://x.com/<handle>, got {url!r}")
        elif m.group(1).lower() != key:
            err(f"@{label}: url handle {m.group(1)!r} does not match handle")

        category = acc["category"]
        if category not in declared_counts and category not in cat_ids:
            err(f"@{label}: unknown category {category!r}")
        else:
            actual_counts[category] += 1

        if acc["language"] not in LANGUAGES:
            err(f"@{label}: language must be one of {LANGUAGES}, got {acc['language']!r}")

        if not isinstance(acc["why_follow"], str) or len(acc["why_follow"].strip()) < 8:
            err(f"@{label}: why_follow must be a non-empty sentence")

        status = acc["status"]
        if status not in STATUSES:
            err(f"@{label}: status must be one of {STATUSES}, got {status!r}")
        if status == "active":
            active_total += 1

        verified_at = parse_date(acc["verified_at"], f"@{label} verified_at")
        if verified_at and updated and verified_at > updated:
            err(f"@{label}: verified_at {verified_at} is after updated_at {updated}")

        sample = acc["verified_sample_post"]
        sm = STATUS_RE.match(sample) if isinstance(sample, str) else None
        if not sm:
            err(f"@{label}: verified_sample_post must be https://x.com/<handle>/status/<id>, got {sample!r}")
        else:
            if sm.group(1).lower() != key:
                err(f"@{label}: sample post belongs to @{sm.group(1)}, not @{handle}")
            posted = snowflake_date(sm.group(2))
            anchor = verified_at or updated
            if anchor:
                if posted > anchor:
                    err(f"@{label}: sample post date {posted} is after verification date {anchor}")
                elif (anchor - posted).days > SAMPLE_WINDOW_DAYS:
                    err(
                        f"@{label}: sample post date {posted} is more than "
                        f"{SAMPLE_WINDOW_DAYS} days before {anchor}"
                    )

        if "caveat" in acc and (not isinstance(acc["caveat"], str) or not acc["caveat"].strip()):
            err(f"@{label}: caveat must be a non-empty string when present")

    if not isinstance(data["total"], int) or isinstance(data["total"], bool):
        err(f"total: must be an integer, got {data['total']!r}")
    elif data["total"] != len(accounts):
        err(f"total: declared {data['total']} but accounts has {len(accounts)} rows")
    elif data["total"] != active_total:
        err(f"total: declared {data['total']} but {active_total} accounts are active")

    for cid, declared in declared_counts.items():
        actual = actual_counts.get(cid, 0)
        if declared != actual:
            err(f"category {cid}: declared count {declared} but found {actual}")

    check_csv(accounts)
    report()
    return 1 if errors else 0


def check_csv(accounts):
    try:
        raw = CSV_PATH.read_bytes()
    except OSError as exc:
        err(f"data/accounts.csv: cannot read: {exc}")
        return
    if raw.startswith(b"\xef\xbb\xbf"):
        err("data/accounts.csv: unexpected UTF-8 BOM")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        err(f"data/accounts.csv: not valid UTF-8: {exc}")
        return
    reader = csv.DictReader(text.splitlines())
    if reader.fieldnames != list(CSV_FIELDS):
        err(f"data/accounts.csv: header {reader.fieldnames} != {list(CSV_FIELDS)}")
        return
    rows = list(reader)
    if len(rows) != len(accounts):
        err(f"data/accounts.csv: {len(rows)} rows but JSON has {len(accounts)} accounts")
    for i, (row, acc) in enumerate(zip(rows, accounts)):
        if not isinstance(acc, dict):
            continue
        for field in CSV_FIELDS:
            expected = acc.get(field, "")
            if expected is None:
                expected = ""
            expected = str(expected)
            actual = row.get(field, "")
            if actual != expected:
                err(
                    f"data/accounts.csv row {i + 2}: {field} differs from JSON "
                    f"({actual!r} != {expected!r})"
                )


def report():
    if errors:
        print(f"{len(errors)} problem(s):")
        for item in errors:
            print(f"- {item}")
    else:
        print("ok: data/accounts.json and data/accounts.csv are valid")


if __name__ == "__main__":
    sys.exit(main())
