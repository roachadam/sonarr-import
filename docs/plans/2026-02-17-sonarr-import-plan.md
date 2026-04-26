# Sonarr Import Script Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a CLI script that imports TV media files from a staging folder into Sonarr via its v3 API, with auto-matching, preview, and confirmation.

**Architecture:** Single-file Python script. A `SonarrClient` class wraps all API calls. Top-level functions handle CLI parsing, display, and orchestration. No classes beyond the API client.

**Tech Stack:** Python 3.9+, `requests`, stdlib (`argparse`, `difflib`, `json`, `time`, `sys`, `os`)

---

### Task 1: Project Setup and CLI Argument Parsing

**Files:**
- Create: `sonarr_import.py`
- Create: `tests/test_cli.py`

**Step 1: Write the failing test**

```python
# tests/test_cli.py
import subprocess
import sys

def test_cli_help_exits_zero():
    result = subprocess.run(
        [sys.executable, "sonarr_import.py", "--help"],
        capture_output=True, text=True
    )
    assert result.returncode == 0
    assert "folder" in result.stdout.lower()

def test_cli_missing_folder_exits_nonzero():
    result = subprocess.run(
        [sys.executable, "sonarr_import.py"],
        capture_output=True, text=True
    )
    assert result.returncode != 0

def test_cli_parses_all_arguments():
    result = subprocess.run(
        [sys.executable, "sonarr_import.py", "/tmp/test",
         "--series", "Breaking Bad",
         "--url", "http://myhost:8989",
         "--api-key", "abc123",
         "--import-mode", "copy",
         "--dry-run", "--yes",
         "--dump-args"],
        capture_output=True, text=True
    )
    assert result.returncode == 0
    assert '"folder": "/tmp/test"' in result.stdout
    assert '"series": "Breaking Bad"' in result.stdout
    assert '"import_mode": "copy"' in result.stdout
    assert '"dry_run": true' in result.stdout
    assert '"yes": true' in result.stdout
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_cli.py -v`
Expected: FAIL — `sonarr_import.py` does not exist

**Step 3: Write minimal implementation**

```python
#!/usr/bin/env python3
"""Import TV media files into Sonarr from a staging folder."""

import argparse
import json
import os
import sys


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Import TV media files into Sonarr from a staging folder."
    )
    parser.add_argument("folder", help="Path to staging folder containing media files")
    parser.add_argument("--series", help="Series name to match against Sonarr library")
    parser.add_argument("--series-id", type=int, help="Sonarr series ID (skips matching)")
    parser.add_argument(
        "--url",
        default=os.environ.get("SONARR_URL", "http://localhost:8989"),
        help="Sonarr base URL (default: $SONARR_URL or http://localhost:8989)",
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("SONARR_API_KEY"),
        help="Sonarr API key (default: $SONARR_API_KEY)",
    )
    parser.add_argument(
        "--import-mode",
        choices=["move", "copy"],
        default="move",
        help="Import mode (default: move)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Show what would happen without importing")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation prompt")
    parser.add_argument("--dump-args", action="store_true", help=argparse.SUPPRESS)

    args = parser.parse_args(argv)
    return args


def main():
    args = parse_args()

    if args.dump_args:
        print(json.dumps({
            "folder": args.folder,
            "series": args.series,
            "series_id": args.series_id,
            "url": args.url,
            "api_key": args.api_key,
            "import_mode": args.import_mode,
            "dry_run": args.dry_run,
            "yes": args.yes,
        }, indent=2))
        return

    if not args.api_key:
        print("Error: --api-key is required (or set SONARR_API_KEY)", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
```

**Step 4: Run tests to verify they pass**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_cli.py -v`
Expected: 3 PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_cli.py
git commit -m "feat: add CLI argument parsing"
```

---

### Task 2: SonarrClient — Connection and Series Listing

**Files:**
- Modify: `sonarr_import.py`
- Create: `tests/test_sonarr_client.py`

**Step 1: Write the failing tests**

```python
# tests/test_sonarr_client.py
import json
from unittest.mock import patch, MagicMock

# We'll import after creating the class
import sys
sys.path.insert(0, ".")
from sonarr_import import SonarrClient


def _mock_response(json_data, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.raise_for_status.return_value = None
    if status_code >= 400:
        resp.raise_for_status.side_effect = Exception(f"HTTP {status_code}")
    return resp


class TestSonarrClientConnect:
    @patch("sonarr_import.requests.Session.get")
    def test_check_connection_success(self, mock_get):
        mock_get.return_value = _mock_response({"version": "3.0.0"})
        client = SonarrClient("http://localhost:8989", "testkey")
        client.check_connection()  # should not raise

    @patch("sonarr_import.requests.Session.get")
    def test_check_connection_failure(self, mock_get):
        mock_get.return_value = _mock_response({}, status_code=401)
        client = SonarrClient("http://localhost:8989", "testkey")
        try:
            client.check_connection()
            assert False, "Should have raised"
        except SystemExit:
            pass


class TestSonarrClientSeries:
    @patch("sonarr_import.requests.Session.get")
    def test_get_series_list(self, mock_get):
        series_data = [
            {"id": 1, "title": "Breaking Bad", "path": "/tv/Breaking Bad"},
            {"id": 2, "title": "Better Call Saul", "path": "/tv/Better Call Saul"},
        ]
        mock_get.return_value = _mock_response(series_data)
        client = SonarrClient("http://localhost:8989", "testkey")
        result = client.get_series()
        assert len(result) == 2
        assert result[0]["title"] == "Breaking Bad"
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_sonarr_client.py -v`
Expected: FAIL — `SonarrClient` not defined

**Step 3: Write minimal implementation**

Add to `sonarr_import.py` (before `parse_args`):

```python
import requests


class SonarrClient:
    def __init__(self, base_url, api_key):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update({
            "X-Api-Key": api_key,
            "Content-Type": "application/json",
        })

    def _get(self, endpoint, params=None):
        resp = self.session.get(f"{self.base_url}/api/v3/{endpoint}", params=params)
        resp.raise_for_status()
        return resp.json()

    def _post(self, endpoint, data):
        resp = self.session.post(
            f"{self.base_url}/api/v3/{endpoint}", json=data
        )
        resp.raise_for_status()
        return resp.json()

    def check_connection(self):
        try:
            self._get("system/status")
        except Exception as e:
            print(f"Error: Could not connect to Sonarr at {self.base_url}: {e}", file=sys.stderr)
            sys.exit(1)

    def get_series(self):
        return self._get("series")
```

**Step 4: Run tests to verify they pass**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_sonarr_client.py -v`
Expected: 3 PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_sonarr_client.py
git commit -m "feat: add SonarrClient with connection check and series listing"
```

---

### Task 3: Series Fuzzy Matching

**Files:**
- Modify: `sonarr_import.py`
- Create: `tests/test_matching.py`

**Step 1: Write the failing tests**

```python
# tests/test_matching.py
import sys
sys.path.insert(0, ".")
from sonarr_import import find_series_match


SERIES_LIST = [
    {"id": 1, "title": "Breaking Bad", "path": "/tv/Breaking Bad"},
    {"id": 2, "title": "Better Call Saul", "path": "/tv/Better Call Saul"},
    {"id": 3, "title": "The Wire", "path": "/tv/The Wire"},
    {"id": 4, "title": "The Walking Dead", "path": "/tv/The Walking Dead"},
]


def test_exact_match():
    match = find_series_match("Breaking Bad", SERIES_LIST)
    assert match["id"] == 1


def test_case_insensitive_match():
    match = find_series_match("breaking bad", SERIES_LIST)
    assert match["id"] == 1


def test_partial_match():
    match = find_series_match("Breaking.Bad", SERIES_LIST)
    assert match["id"] == 1


def test_no_match_returns_none():
    match = find_series_match("Nonexistent Show", SERIES_LIST)
    assert match is None


def test_folder_name_extraction():
    """Match even when input looks like a folder path basename."""
    match = find_series_match("Breaking Bad Season 1", SERIES_LIST)
    assert match["id"] == 1
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_matching.py -v`
Expected: FAIL — `find_series_match` not defined

**Step 3: Write minimal implementation**

Add to `sonarr_import.py`:

```python
import difflib
import re


def _normalize_title(title):
    """Normalize a title for comparison: lowercase, strip common suffixes, collapse whitespace."""
    title = title.lower()
    title = re.sub(r'[._\-]', ' ', title)
    title = re.sub(r'\bseason\s*\d+\b', '', title)
    title = re.sub(r'\bs\d{1,2}\b', '', title)
    title = title.strip()
    return title


def find_series_match(query, series_list, threshold=0.6):
    """Find the best matching series from the list. Returns None if no good match."""
    normalized_query = _normalize_title(query)

    best_match = None
    best_ratio = 0.0

    for series in series_list:
        normalized_title = _normalize_title(series["title"])

        # Exact match after normalization
        if normalized_query == normalized_title:
            return series

        ratio = difflib.SequenceMatcher(None, normalized_query, normalized_title).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_match = series

    if best_ratio >= threshold:
        return best_match
    return None


def get_series_candidates(query, series_list, n=5):
    """Return the top N closest series matches for display."""
    normalized_query = _normalize_title(query)
    scored = []
    for series in series_list:
        normalized_title = _normalize_title(series["title"])
        ratio = difflib.SequenceMatcher(None, normalized_query, normalized_title).ratio()
        scored.append((ratio, series))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [s for _, s in scored[:n]]
```

**Step 4: Run tests to verify they pass**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_matching.py -v`
Expected: 5 PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_matching.py
git commit -m "feat: add fuzzy series matching"
```

---

### Task 4: Manual Import Scan and Display

**Files:**
- Modify: `sonarr_import.py`
- Create: `tests/test_scan_display.py`

**Step 1: Write the failing tests**

```python
# tests/test_scan_display.py
import sys
from unittest.mock import patch, MagicMock
from io import StringIO

sys.path.insert(0, ".")
from sonarr_import import SonarrClient, format_import_table


SCAN_RESPONSE = [
    {
        "id": 1,
        "path": "/downloads/Show.S01E01.mkv",
        "relativePath": "Show.S01E01.mkv",
        "name": "Show.S01E01.mkv",
        "size": 1500000000,
        "series": {"id": 5, "title": "Show"},
        "seasonNumber": 1,
        "episodes": [{"id": 42, "seasonNumber": 1, "episodeNumber": 1, "title": "Pilot"}],
        "quality": {"quality": {"id": 7, "name": "Bluray-1080p"}, "revision": {"version": 1, "real": 0}},
        "languages": [{"id": 1, "name": "English"}],
        "rejections": [],
        "releaseType": "singleEpisode",
    },
    {
        "id": 2,
        "path": "/downloads/Show.S01E02.mkv",
        "relativePath": "Show.S01E02.mkv",
        "name": "Show.S01E02.mkv",
        "size": 1400000000,
        "series": {"id": 5, "title": "Show"},
        "seasonNumber": 1,
        "episodes": [{"id": 43, "seasonNumber": 1, "episodeNumber": 2, "title": "Second"}],
        "quality": {"quality": {"id": 7, "name": "Bluray-1080p"}, "revision": {"version": 1, "real": 0}},
        "languages": [{"id": 1, "name": "English"}],
        "rejections": [],
        "releaseType": "singleEpisode",
    },
    {
        "id": 3,
        "path": "/downloads/random_file.txt",
        "relativePath": "random_file.txt",
        "name": "random_file.txt",
        "size": 100,
        "series": None,
        "seasonNumber": 0,
        "episodes": [],
        "quality": {"quality": {"id": 0, "name": "Unknown"}, "revision": {"version": 1, "real": 0}},
        "languages": [],
        "rejections": [{"type": "permanent", "reason": "Unable to parse file"}],
        "releaseType": "unknown",
    },
]


class TestSonarrClientScan:
    @patch("sonarr_import.requests.Session.get")
    def test_get_manual_import(self, mock_get):
        mock_get.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value=SCAN_RESPONSE),
            raise_for_status=MagicMock(),
        )
        client = SonarrClient("http://localhost:8989", "testkey")
        result = client.get_manual_import("/downloads", series_id=5)
        assert len(result) == 3
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        assert "manualimport" in call_args[0][0]


def test_format_import_table_shows_matched():
    output = format_import_table(SCAN_RESPONSE)
    assert "S01E01" in output
    assert "S01E02" in output
    assert "Bluray-1080p" in output


def test_format_import_table_shows_unmatched():
    output = format_import_table(SCAN_RESPONSE)
    assert "random_file.txt" in output
    assert "Unable to parse" in output or "unmatched" in output.lower() or "rejected" in output.lower()
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_scan_display.py -v`
Expected: FAIL — `get_manual_import` and `format_import_table` not defined

**Step 3: Write minimal implementation**

Add `get_manual_import` method to `SonarrClient`:

```python
    def get_manual_import(self, folder, series_id=None):
        params = {"folder": folder, "filterExistingFiles": "true"}
        if series_id is not None:
            params["seriesId"] = series_id
        return self._get("manualimport", params=params)
```

Add `format_import_table` function:

```python
def format_import_table(items):
    """Format manual import items into a readable table."""
    matched = []
    unmatched = []

    for item in items:
        if item.get("series") and item.get("episodes"):
            matched.append(item)
        else:
            unmatched.append(item)

    lines = []

    if matched:
        # Header
        lines.append(f"{'File':<40} {'Episode':<12} {'Quality':<16} {'Size':>10}")
        lines.append("-" * 80)

        for item in matched:
            name = item.get("relativePath") or item.get("name", "?")
            if len(name) > 38:
                name = "..." + name[-35:]

            eps = item.get("episodes", [])
            if eps:
                ep = eps[0]
                ep_str = f"S{ep.get('seasonNumber', 0):02d}E{ep.get('episodeNumber', 0):02d}"
            else:
                ep_str = "?"

            quality = item.get("quality", {}).get("quality", {}).get("name", "Unknown")

            size_bytes = item.get("size", 0)
            if size_bytes >= 1_000_000_000:
                size_str = f"{size_bytes / 1_000_000_000:.1f} GB"
            elif size_bytes >= 1_000_000:
                size_str = f"{size_bytes / 1_000_000:.0f} MB"
            else:
                size_str = f"{size_bytes} B"

            rejections = item.get("rejections", [])
            rej_str = ""
            if rejections:
                reasons = [r.get("reason", "?") for r in rejections]
                rej_str = f"  [!] {'; '.join(reasons)}"

            lines.append(f"{name:<40} {ep_str:<12} {quality:<16} {size_str:>10}{rej_str}")

    if unmatched:
        lines.append("")
        lines.append("Unmatched/Rejected files:")
        for item in unmatched:
            name = item.get("relativePath") or item.get("name", "?")
            rejections = item.get("rejections", [])
            reasons = [r.get("reason", "?") for r in rejections]
            reason_str = "; ".join(reasons) if reasons else "No match"
            lines.append(f"  - {name}: {reason_str}")

    return "\n".join(lines)
```

**Step 4: Run tests to verify they pass**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_scan_display.py -v`
Expected: 3 PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_scan_display.py
git commit -m "feat: add manual import scanning and display formatting"
```

---

### Task 5: Import Execution and Command Monitoring

**Files:**
- Modify: `sonarr_import.py`
- Create: `tests/test_import_execute.py`

**Step 1: Write the failing tests**

```python
# tests/test_import_execute.py
import sys
from unittest.mock import patch, MagicMock, call

sys.path.insert(0, ".")
from sonarr_import import SonarrClient, build_import_payload


MATCHED_ITEMS = [
    {
        "path": "/downloads/Show.S01E01.mkv",
        "folderName": "Show S01",
        "series": {"id": 5, "title": "Show"},
        "seasonNumber": 1,
        "episodes": [{"id": 42, "seasonNumber": 1, "episodeNumber": 1, "title": "Pilot"}],
        "quality": {"quality": {"id": 7, "name": "Bluray-1080p"}, "revision": {"version": 1, "real": 0}},
        "languages": [{"id": 1, "name": "English"}],
        "rejections": [],
        "releaseGroup": "",
        "indexerFlags": 0,
        "releaseType": "singleEpisode",
    },
]


def test_build_import_payload():
    payload = build_import_payload(MATCHED_ITEMS, import_mode="move")
    assert payload["name"] == "ManualImport"
    assert payload["importMode"] == "move"
    assert len(payload["files"]) == 1
    f = payload["files"][0]
    assert f["path"] == "/downloads/Show.S01E01.mkv"
    assert f["seriesId"] == 5
    assert f["episodeIds"] == [42]


class TestSonarrClientImport:
    @patch("sonarr_import.requests.Session.post")
    def test_execute_import(self, mock_post):
        mock_post.return_value = MagicMock(
            status_code=200,
            json=MagicMock(return_value={"id": 99, "name": "ManualImport", "status": "queued"}),
            raise_for_status=MagicMock(),
        )
        client = SonarrClient("http://localhost:8989", "testkey")
        payload = build_import_payload(MATCHED_ITEMS, import_mode="move")
        result = client.execute_command(payload)
        assert result["id"] == 99

    @patch("sonarr_import.requests.Session.get")
    def test_wait_for_command(self, mock_get):
        # First call: started, second call: completed
        mock_get.side_effect = [
            MagicMock(status_code=200, json=MagicMock(return_value={"id": 99, "status": "started"}), raise_for_status=MagicMock()),
            MagicMock(status_code=200, json=MagicMock(return_value={"id": 99, "status": "completed"}), raise_for_status=MagicMock()),
        ]
        client = SonarrClient("http://localhost:8989", "testkey")
        result = client.wait_for_command(99, poll_interval=0)
        assert result["status"] == "completed"
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_import_execute.py -v`
Expected: FAIL — `build_import_payload`, `execute_command`, `wait_for_command` not defined

**Step 3: Write minimal implementation**

Add `build_import_payload` function:

```python
def build_import_payload(matched_items, import_mode="move"):
    """Build the ManualImport command payload from matched scan items."""
    files = []
    for item in matched_items:
        episodes = item.get("episodes", [])
        episode_ids = [ep["id"] for ep in episodes]
        series = item.get("series", {})

        files.append({
            "path": item["path"],
            "folderName": item.get("folderName", ""),
            "seriesId": series.get("id"),
            "episodeIds": episode_ids,
            "quality": item["quality"],
            "languages": item.get("languages", [{"id": 1, "name": "English"}]),
            "releaseGroup": item.get("releaseGroup", ""),
            "indexerFlags": item.get("indexerFlags", 0),
            "releaseType": item.get("releaseType", "singleEpisode"),
            "downloadId": item.get("downloadId", ""),
        })

    return {
        "name": "ManualImport",
        "importMode": import_mode,
        "files": files,
    }
```

Add methods to `SonarrClient`:

```python
    def execute_command(self, payload):
        return self._post("command", payload)

    def wait_for_command(self, command_id, poll_interval=2, timeout=300):
        import time
        elapsed = 0
        while elapsed < timeout:
            result = self._get(f"command/{command_id}")
            status = result.get("status", "").lower()
            if status in ("completed", "failed"):
                return result
            time.sleep(poll_interval)
            elapsed += poll_interval
        return result
```

**Step 4: Run tests to verify they pass**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_import_execute.py -v`
Expected: 3 PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_import_execute.py
git commit -m "feat: add import payload building and command execution"
```

---

### Task 6: Wire Up main() — Full Orchestration

**Files:**
- Modify: `sonarr_import.py`
- Create: `tests/test_main_flow.py`

**Step 1: Write the failing test**

```python
# tests/test_main_flow.py
import sys
from unittest.mock import patch, MagicMock

sys.path.insert(0, ".")
from sonarr_import import run_import

SERIES_LIST = [
    {"id": 5, "title": "Breaking Bad", "path": "/tv/Breaking Bad"},
]

SCAN_RESPONSE = [
    {
        "id": 1,
        "path": "/downloads/Breaking.Bad.S01E01.mkv",
        "relativePath": "Breaking.Bad.S01E01.mkv",
        "name": "Breaking.Bad.S01E01.mkv",
        "size": 1500000000,
        "series": {"id": 5, "title": "Breaking Bad"},
        "seasonNumber": 1,
        "episodes": [{"id": 42, "seasonNumber": 1, "episodeNumber": 1, "title": "Pilot"}],
        "quality": {"quality": {"id": 7, "name": "Bluray-1080p"}, "revision": {"version": 1, "real": 0}},
        "languages": [{"id": 1, "name": "English"}],
        "rejections": [],
        "releaseGroup": "",
        "indexerFlags": 0,
        "releaseType": "singleEpisode",
    },
]

COMMAND_RESPONSE = {"id": 99, "name": "ManualImport", "status": "completed"}


class TestRunImport:
    @patch("sonarr_import.SonarrClient")
    def test_dry_run_does_not_execute(self, MockClient):
        client = MockClient.return_value
        client.get_series.return_value = SERIES_LIST
        client.get_manual_import.return_value = SCAN_RESPONSE

        args = MagicMock()
        args.folder = "/downloads/Breaking Bad"
        args.series = None
        args.series_id = None
        args.import_mode = "move"
        args.dry_run = True
        args.yes = False

        run_import(client, args)

        client.execute_command.assert_not_called()

    @patch("sonarr_import.SonarrClient")
    def test_full_import_with_yes_flag(self, MockClient):
        client = MockClient.return_value
        client.get_series.return_value = SERIES_LIST
        client.get_manual_import.return_value = SCAN_RESPONSE
        client.execute_command.return_value = COMMAND_RESPONSE
        client.wait_for_command.return_value = COMMAND_RESPONSE

        args = MagicMock()
        args.folder = "/downloads/Breaking Bad"
        args.series = None
        args.series_id = None
        args.import_mode = "move"
        args.dry_run = False
        args.yes = True

        run_import(client, args)

        client.execute_command.assert_called_once()

    @patch("sonarr_import.SonarrClient")
    def test_series_id_skips_matching(self, MockClient):
        client = MockClient.return_value
        client.get_manual_import.return_value = SCAN_RESPONSE
        client.execute_command.return_value = COMMAND_RESPONSE
        client.wait_for_command.return_value = COMMAND_RESPONSE

        args = MagicMock()
        args.folder = "/downloads/Breaking Bad"
        args.series = None
        args.series_id = 5
        args.import_mode = "move"
        args.dry_run = True
        args.yes = False

        run_import(client, args)

        client.get_series.assert_not_called()
        client.get_manual_import.assert_called_once()
```

**Step 2: Run tests to verify they fail**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/test_main_flow.py -v`
Expected: FAIL — `run_import` not defined

**Step 3: Write minimal implementation**

Add `run_import` function and update `main()`:

```python
def run_import(client, args):
    """Main orchestration: resolve series, scan, display, confirm, import."""
    # Resolve series
    series_id = args.series_id
    if series_id is None:
        all_series = client.get_series()
        query = args.series or os.path.basename(args.folder.rstrip("/"))
        match = find_series_match(query, all_series)
        if match is None:
            candidates = get_series_candidates(query, all_series)
            print(f"Error: No matching series found for '{query}'.", file=sys.stderr)
            if candidates:
                print("\nClosest matches:", file=sys.stderr)
                for s in candidates:
                    print(f"  [{s['id']}] {s['title']}", file=sys.stderr)
                print("\nRe-run with --series-id <ID> to specify.", file=sys.stderr)
            sys.exit(1)
        series_id = match["id"]
        print(f"Matched series: {match['title']} (ID: {series_id})")

    # Scan folder
    print(f"Scanning {args.folder}...")
    items = client.get_manual_import(args.folder, series_id=series_id)

    if not items:
        print("No importable files found.")
        return

    # Separate matched from unmatched
    matched = [i for i in items if i.get("series") and i.get("episodes")]
    unmatched = [i for i in items if not (i.get("series") and i.get("episodes"))]

    # Display
    print()
    print(format_import_table(items))
    print()
    print(f"{len(matched)} file(s) ready to import, {len(unmatched)} unmatched/rejected.")

    if not matched:
        print("Nothing to import.")
        return

    if args.dry_run:
        print("[dry-run] No files were imported.")
        return

    # Confirm
    if not args.yes:
        answer = input(f"Import {len(matched)} file(s)? [y/N] ").strip().lower()
        if answer != "y":
            print("Aborted.")
            return

    # Execute
    payload = build_import_payload(matched, import_mode=args.import_mode)
    print("Submitting import command...")
    result = client.execute_command(payload)
    command_id = result["id"]
    print(f"Command ID: {command_id}, waiting for completion...")

    final = client.wait_for_command(command_id)
    status = final.get("status", "unknown")
    if status == "completed":
        print(f"Import completed successfully.")
    else:
        print(f"Import finished with status: {status}", file=sys.stderr)
        if final.get("message"):
            print(f"Message: {final['message']}", file=sys.stderr)
```

Update `main()`:

```python
def main():
    args = parse_args()

    if getattr(args, "dump_args", False):
        print(json.dumps({
            "folder": args.folder,
            "series": args.series,
            "series_id": args.series_id,
            "url": args.url,
            "api_key": args.api_key,
            "import_mode": args.import_mode,
            "dry_run": args.dry_run,
            "yes": args.yes,
        }, indent=2))
        return

    if not args.api_key:
        print("Error: --api-key is required (or set SONARR_API_KEY)", file=sys.stderr)
        sys.exit(1)

    client = SonarrClient(args.url, args.api_key)
    client.check_connection()
    run_import(client, args)
```

**Step 4: Run all tests**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/ -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add sonarr_import.py tests/test_main_flow.py
git commit -m "feat: wire up main orchestration flow"
```

---

### Task 7: Final Integration — Make Script Executable and Add Requirements

**Files:**
- Create: `requirements.txt`
- Modify: `sonarr_import.py` (ensure shebang is present)

**Step 1: Create requirements.txt**

```
requests>=2.28
```

**Step 2: Make script executable**

```bash
chmod +x sonarr_import.py
```

**Step 3: Run full test suite**

Run: `cd /Users/adamroach/repos/sonarr-import && python -m pytest tests/ -v`
Expected: All tests PASS

**Step 4: Commit**

```bash
git add requirements.txt sonarr_import.py
git commit -m "chore: add requirements.txt, make script executable"
```
