"""Compare every hosted historical OHLCV record with the source repo's NQ CSVs."""
import argparse
import csv
import gzip
import io
import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repository", type=Path)
parser.add_argument("--ref", default="origin/main")
args = parser.parse_args()
git = ["git", "-C", str(args.repository)]
days = json.loads(Path("history/days.json").read_text(encoding="utf-8"))
expected = {}
for day in days:
    for minute, open_, high, low, close, volume in day["bars"]:
        expected[day["td"], minute] = (
            *(day["base"] + tick / 4 for tick in (open_, high, low, close)),
            volume,
        )

files = subprocess.check_output([*git, "ls-tree", "-r", "--name-only", args.ref, "data"], text=True).splitlines()
exchange = ZoneInfo("America/New_York")
seen = set()
for name in files:
    if not (name.startswith("data/NQ_1m_") and name.endswith(".csv.gz")):
        continue
    with subprocess.Popen([*git, "show", f"{args.ref}:{name}"], stdout=subprocess.PIPE) as process:
        with io.TextIOWrapper(gzip.GzipFile(fileobj=process.stdout), encoding="utf-8-sig") as source:
            for row in csv.DictReader(source):
                timestamp = datetime.fromisoformat(row.get("timestamp_utc") or row["timestamp_taipei"]).astimezone(exchange)
                key = timestamp.date().isoformat(), timestamp.hour * 60 + timestamp.minute
                if key not in expected:
                    continue
                actual = tuple(float(row[column]) for column in ("open", "high", "low", "close", "volume"))
                if actual != expected[key]:
                    raise SystemExit(f"Mismatch at {key}: {actual} != {expected[key]}")
                seen.add(key)
        if process.wait():
            raise SystemExit(f"Unable to read {args.ref}:{name}")
if missing := expected.keys() - seen:
    raise SystemExit(f"Missing {len(missing)} source bars, first: {min(missing)}")
print(f"PASS: {len(seen):,} original NQ OHLCV bars match the raw one-minute CSVs")
