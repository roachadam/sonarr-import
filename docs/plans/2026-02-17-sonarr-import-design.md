# Sonarr Import Script Design

## Problem

Sonarr's UI makes it painful to manually import a folder of TV series media files — you have to click through each episode to specify which is which. We need a CLI script that automates this via Sonarr's API.

## Solution

A single-file Python script (`sonarr-import.py`) that uses Sonarr's v3 API to scan a staging folder, auto-match files to episodes, display what will happen, and execute the import.

## CLI Interface

```
sonarr-import <folder> [--series "Show Name"] [--series-id 123] \
    [--url http://localhost:8989] [--api-key KEY] \
    [--import-mode move|copy] [--dry-run] [--yes]
```

| Argument | Description |
|----------|-------------|
| `<folder>` | Path to staging folder containing media files |
| `--series` | Explicit series name to match against Sonarr library |
| `--series-id` | Explicit Sonarr series ID (skips matching) |
| `--url` | Sonarr base URL (default: `$SONARR_URL` or `http://localhost:8989`) |
| `--api-key` | Sonarr API key (default: `$SONARR_API_KEY`) |
| `--import-mode` | `move` (default) or `copy` |
| `--dry-run` | Show what would happen without importing |
| `--yes` | Skip confirmation prompt |

## Workflow

1. **Connect & validate** — `GET /api/v3/system/status` to verify connectivity and API key.
2. **Resolve series** — If `--series` or `--series-id` provided, use that. Otherwise, extract series name from folder name and fuzzy-match against `GET /api/v3/series` using `difflib.SequenceMatcher`. If no match or ambiguous, print candidates and exit.
3. **Scan folder** — `GET /api/v3/manualimport?folder=...&seriesId=...&filterExistingFiles=true` to get Sonarr's auto-parsed file list.
4. **Display results** — Print a table showing each file: filename, matched season/episode, quality, and any rejections. Highlight unmatched or rejected files.
5. **Confirm** — Unless `--yes`, prompt "Import N files? [y/N]".
6. **Execute** — `POST /api/v3/command` with `name: ManualImport` and the matched files array.
7. **Monitor** — Poll `GET /api/v3/command/{id}` until complete, print final status.

## API Endpoints Used

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/v3/system/status` | GET | Verify connectivity |
| `/api/v3/series` | GET | List all series for matching |
| `/api/v3/manualimport` | GET | Scan folder, get auto-parsed file list |
| `/api/v3/command` | POST | Execute ManualImport command |
| `/api/v3/command/{id}` | GET | Poll import status |

## Error Handling

- **No series match** — Print top 5 closest matches with IDs so user can re-run with `--series-id`.
- **Ambiguous match** — Show all close candidates, ask user to be more specific.
- **Unmatched files** — Listed separately with warning; don't block import of matched files.
- **Rejections** — Show per-file rejection reasons. Excluded from import unless only quality-related.
- **Docker paths** — No path translation; user must pass container-visible paths if Sonarr is in Docker.

## Dependencies

- `requests` (only external dependency)
- stdlib: `argparse`, `difflib`, `os`, `json`, `time`, `sys`

## File Structure

```
sonarr-import/
├── sonarr_import.py    # Single-file script
├── docs/
│   └── plans/
│       └── 2026-02-17-sonarr-import-design.md
```
