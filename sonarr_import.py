#!/usr/bin/env python3
"""Import TV media files into Sonarr from a staging folder."""

import argparse
import difflib
import json
import os
import re
import sys
import time

import requests
try:
    from dotenv import load_dotenv
except ImportError:  # Optional convenience for local .env files.
    load_dotenv = None

if load_dotenv is not None:
    load_dotenv()

STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"


def _normalize_title(title):
    """Normalize a title for comparison: lowercase, strip common suffixes, collapse whitespace."""
    title = title.lower()
    title = re.sub(r'[._\-]', ' ', title)
    title = re.sub(r'\bseason\s*\d+\b', '', title)
    title = re.sub(r'\bs\d{1,2}\b', '', title)
    title = re.sub(r'\s+', ' ', title).strip()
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
        except requests.RequestException:
            print(f"Error: Could not connect to Sonarr at {self.base_url}", file=sys.stderr)
            sys.exit(1)

    def get_series(self):
        return self._get("series")

    def get_manual_import(self, folder, series_id=None):
        params = {"folder": folder, "filterExistingFiles": "true"}
        if series_id is not None:
            params["seriesId"] = series_id
        return self._get("manualimport", params=params)

    def execute_command(self, payload):
        return self._post("command", payload)

    def wait_for_command(self, command_id, poll_interval=2, timeout=300):
        elapsed = 0
        while elapsed < timeout:
            result = self._get(f"command/{command_id}")
            status = result.get("status", "").lower()
            if status in (STATUS_COMPLETED, STATUS_FAILED):
                return result
            time.sleep(poll_interval)
            elapsed += poll_interval
        return {"status": "timeout"}


def format_import_table(items):
    """Format manual import items into a readable table."""
    matched = []
    unmatched = []

    for item in items:
        if item.get("series") and item.get("episodes"):
            matched.append(item)
        else:
            unmatched.append(item)

    matched.sort(
        key=lambda item: tuple(
            (ep.get("seasonNumber", 0), ep.get("episodeNumber", 0))
            for ep in sorted(
                item.get("episodes", []),
                key=lambda ep: (ep.get("seasonNumber", 0), ep.get("episodeNumber", 0)),
            )
        ) or ((float("inf"), float("inf")),)
    )

    lines = []

    if matched:
        episode_strings = []
        for item in matched:
            eps = item.get("episodes", [])
            if eps:
                episode_strings.append(
                    ",".join(
                        f"S{ep.get('seasonNumber', 0):02d}E{ep.get('episodeNumber', 0):02d}"
                        for ep in sorted(
                            eps,
                            key=lambda ep: (ep.get("seasonNumber", 0), ep.get("episodeNumber", 0)),
                        )
                    )
                )
            else:
                episode_strings.append("?")

        episode_width = max(12, *(len(ep) for ep in episode_strings)) if episode_strings else 12

        # Header
        lines.append(f"{'File':<40} {'Episode':<{episode_width}} {'Quality':<16} {'Size':>10}")
        lines.append("-" * (40 + 1 + episode_width + 1 + 16 + 1 + 10))

        for item, ep_str in zip(matched, episode_strings):
            name = item.get("relativePath") or item.get("name", "?")
            if len(name) > 38:
                name = "..." + name[-35:]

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

            lines.append(f"{name:<40} {ep_str:<{episode_width}} {quality:<16} {size_str:>10}{rej_str}")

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


def _items_are_within_folder(folder, items):
    """Return True when all import item paths live under the requested folder."""
    folder = os.path.normcase(os.path.abspath(folder))

    for item in items:
        path = item.get("path")
        if not path:
            continue

        candidate = os.path.normcase(os.path.abspath(path))
        try:
            if os.path.commonpath([folder, candidate]) != folder:
                return False
        except ValueError:
            return False

    return True


def _filter_items_for_series(series_id, items):
    """Keep unmatched items and matches that belong to the intended series."""
    filtered = []

    for item in items:
        series = item.get("series")
        if not series or series.get("id") == series_id:
            filtered.append(item)

    return filtered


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
    if items and not _items_are_within_folder(args.folder, items):
        print("Sonarr returned files outside the requested folder; retrying scan without series filter.")
        items = client.get_manual_import(args.folder)
        items = _filter_items_for_series(series_id, items)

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
    if status == STATUS_COMPLETED:
        print("Import completed successfully.")
    else:
        print(f"Import finished with status: {status}", file=sys.stderr)
        if final.get("message"):
            print(f"Message: {final['message']}", file=sys.stderr)
        sys.exit(1)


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

    client = SonarrClient(args.url, args.api_key)
    client.check_connection()
    run_import(client, args)


if __name__ == "__main__":
    main()
