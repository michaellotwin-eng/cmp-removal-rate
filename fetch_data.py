"""Download and verify the 2016 PHM CMP training CSVs recorded in the manifest."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REVISION = "00d443e3f57379e3ad3d12c15a0738282b8210e5"
BASE = f"https://raw.githubusercontent.com/akangel0307/PHM-Data-Challenge/{REVISION}/"


def matches(data, expected_size, expected_sha):
    header = f"blob {len(data)}".encode("ascii") + b"\0"
    return len(data) == expected_size and hashlib.sha1(header + data).hexdigest() == expected_sha


def acquire(record, directory, verify_only):
    target = directory / record["file"]
    size = int(record["size"])
    sha = record["sha"]
    if target.exists() and matches(target.read_bytes(), size, sha):
        return False
    if verify_only:
        raise ValueError(f"Missing or incorrect file: {target.name}")

    url = BASE + quote(record["path"], safe="/")
    request = Request(url, headers={"User-Agent": "CMP-removal-rate-study"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=40) as response:
                data = response.read(size + 1)
            if not matches(data, size, sha):
                raise ValueError(f"Downloaded content failed fingerprint verification: {target.name}")
            break
        except (HTTPError, URLError, TimeoutError, OSError) as error:
            if attempt == 2 or (isinstance(error, HTTPError) and 400 <= error.code < 500 and error.code != 429):
                raise
            time.sleep(2 ** attempt)

    # A failed transfer leaves the previous file intact.
    with tempfile.NamedTemporaryFile(dir=directory, delete=False) as scratch:
        temp_path = Path(scratch.name)
    try:
        temp_path.write_bytes(data)
        os.replace(temp_path, target)
    finally:
        temp_path.unlink(missing_ok=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true",
                        help="check existing files offline without downloading")
    args = parser.parse_args()
    with (ROOT / "source-manifest.csv").open(encoding="utf-8", newline="") as manifest:
        records = list(csv.DictReader(manifest))
    directory = ROOT / "raw"
    directory.mkdir(exist_ok=True)
    downloaded = 0
    for i, record in enumerate(records, 1):
        downloaded += acquire(record, directory, args.verify_only)
        if i % 25 == 0 or i == len(records):
            print(f"Verified {i}/{len(records)} input files")
    print(f"{downloaded} downloaded, {len(records) - downloaded} already verified")


if __name__ == "__main__":
    main()
