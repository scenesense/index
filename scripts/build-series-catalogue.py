#!/usr/bin/env python3
"""Build data/series-catalogue.json from index.json plus the batch addition files.

The site used to fetch data/series/index.json and then twenty-two separate
index-additions-*.json files before the library count settled. This script folds
all of those sources into one file so the browser makes a single request and the
counter is correct on the first paint.

The batch files stay in the repository as the historical record of each import.
This generated file is the thing the site reads.

Usage:
    python scripts/build-series-catalogue.py            write the merged file
    python scripts/build-series-catalogue.py --check    verify it matches sources

--check fails for missing series, changed details, or a rating that the
library would skip. An extra true flag only costs a few requests.
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path("data/series")
OUTPUT = Path("data/series-catalogue.json")

# Order matters: index.json first, then the batches in the order the previous
# runtime loader requested them. Earlier entries win when an id repeats.
ADDITION_SOURCES = [
    "index-additions.json",
    "index-additions-sep06.json",
    "index-additions-melrose.json",
    "index-additions-mscl.json",
    "index-additions-nautilus.json",
    "index-additions-northern-exposure.json",
    "index-additions-mr-sunshine.json",
    "index-additions-one-tree-hill.json",
    "index-additions-one-big-happy.json",
    "index-additions-october-road.json",
    "index-additions-missions.json",
    "index-additions-les-grandes-grandes-vacances.json",
    "index-additions-pat-and-mat.json",
    "index-additions-rick-steins-odysseys.json",
    "index-additions-sep08-r.json",
    "index-additions-sep08-s.json",
    "index-additions-sep09-t.json",
    "index-additions-sep09-u.json",
    "index-additions-sep09-tc.json",
    "index-additions-sep10-l.json",
    "index-additions-sep10-fkl.json",
    "index-additions-sep11-last.json",
]


def read_series(path):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SystemExit(f"SERIES CATALOGUE FAILED: missing source {path}")
    except Exception as exc:
        raise SystemExit(f"SERIES CATALOGUE FAILED: {path}: invalid JSON: {exc}")
    series = payload.get("series")
    if not isinstance(series, list):
        raise SystemExit(f"SERIES CATALOGUE FAILED: {path}: 'series' is not an array")
    return series


def series_folder(series_id):
    """Mirror tvSeriesFolder() in series-tv.js: drop a trailing four-digit year."""
    return re.sub(r"-\d{4}$", "", series_id)


def file_has_ratings(path):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    except Exception as exc:
        raise SystemExit(f"SERIES CATALOGUE FAILED: {path}: invalid JSON: {exc}")
    if payload.get("seasonRatings"):
        return True
    for episode in payload.get("episodes", []):
        if isinstance(episode, dict) and episode.get("ratings"):
            return True
    return False


def rating_state(entry):
    """True when any season file for this series holds at least one saved rating.

    The runtime uses this to skip downloading season files that cannot contain any
    score. Reading a whole series is cheap here and saves hundreds of browser
    requests per page view.
    """
    folder = ROOT / series_folder(entry["id"])
    if not folder.is_dir():
        return False
    for candidate in sorted(folder.glob("season-*.json")):
        if candidate.name.endswith("-meta.json"):
            continue
        if file_has_ratings(candidate):
            return True
    return False


def build():
    ordered = []
    seen = {}
    duplicates = 0
    sources = [ROOT / "index.json"] + [ROOT / name for name in ADDITION_SOURCES]

    for path in sources:
        for entry in read_series(path):
            series_id = entry.get("id")
            if not isinstance(series_id, str) or not series_id:
                raise SystemExit(f"SERIES CATALOGUE FAILED: {path}: entry without an id")
            if series_id in seen:
                duplicates += 1
                continue
            seen[series_id] = path
            ordered.append(entry)

    for entry in ordered:
        entry["hasRatings"] = rating_state(entry)

    return sources, ordered, duplicates


def render(ordered):
    payload = {"version": 1, "series": ordered}
    # Repository convention: compact separators, CRLF line endings, trailing newline.
    return (json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\r\n").encode("utf-8")


def without_flags(entries):
    """Copy of a series list with the hasRatings flag removed from every entry.

    Comparing the two catalogues without this flag is what makes the check strict
    about the things that break the page: a series that has gone missing, a new
    one that was never merged, changed titles or season lists, or a reordered
    library.
    """
    return [{key: value for key, value in entry.items() if key != "hasRatings"} for entry in entries]


def flag_map(entries):
    return {entry.get("id"): bool(entry.get("hasRatings")) for entry in entries}


def main():
    check = "--check" in sys.argv[1:]
    sources, ordered, duplicates = build()

    if not check:
        OUTPUT.write_bytes(render(ordered))
        rated = sum(1 for entry in ordered if entry["hasRatings"])
        print(
            "SERIES CATALOGUE WRITTEN: "
            f"{OUTPUT} from {len(sources)} sources, {len(ordered)} unique series, "
            f"{duplicates} duplicate id(s) skipped, {rated} with saved ratings."
        )
        return 0

    if not OUTPUT.exists():
        print(f"SERIES CATALOGUE CHECK FAILED: {OUTPUT} does not exist.")
        return 1

    actual = OUTPUT.read_bytes()
    try:
        committed = json.loads(actual.decode("utf-8")).get("series")
        if not isinstance(committed, list):
            raise ValueError("'series' is not an array")
    except Exception as exc:
        print(f"SERIES CATALOGUE CHECK FAILED: {OUTPUT} is not readable: {exc}")
        return 1

    # Hard check: everything except the rating flag.
    if render(without_flags(committed)) != render(without_flags(ordered)):
        print(
            "SERIES CATALOGUE CHECK FAILED: the committed catalogue no longer matches "
            "index.json plus the batch addition files.\n"
            "A series has been added, removed, reordered, or its details changed without "
            "rebuilding the catalogue the site reads.\n"
            "Run: python scripts/build-series-catalogue.py\n"
            f"  committed entries: {len(committed)}   sources: {len(ordered)}"
        )
        return 1

    # A false negative hides scores. A false positive just loads an empty season.
    committed_flags, expected_flags = flag_map(committed), flag_map(ordered)
    hidden = [sid for sid, rated in expected_flags.items() if rated and not committed_flags.get(sid)]
    if hidden:
        print(
            "SERIES CATALOGUE CHECK FAILED: saved ratings require hasRatings=true for "
            + ", ".join(hidden) + ". Run python scripts/build-series-catalogue.py."
        )
        return 1
    stale = [series_id for series_id in expected_flags if committed_flags.get(series_id) != expected_flags[series_id]]
    rated = sum(1 for entry in ordered if entry["hasRatings"])
    if stale:
        preview = ", ".join(stale[:8]) + (", ..." if len(stale) > 8 else "")
        print(
            f"::warning title=Series catalogue::hasRatings is stale for {len(stale)} "
            f"series ({preview}). Scores still display; run "
            "python scripts/build-series-catalogue.py to refresh the flag."
        )
        print(
            "SERIES CATALOGUE CHECK PASSED: "
            f"{OUTPUT} matches {len(sources)} sources for series, order and details; "
            f"{len(stale)} hasRatings flag(s) are out of date and {rated} series have saved ratings."
        )
        return 0

    print(
        "SERIES CATALOGUE CHECK PASSED: "
        f"{OUTPUT} matches {len(sources)} sources, {len(ordered)} unique series, "
        f"{rated} with saved ratings."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
