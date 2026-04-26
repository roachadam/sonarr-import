# sonarr-import

CLI helper for bulk manual imports into Sonarr.

Sonarr's UI works fine for one-off manual imports, but it gets tedious when you have a whole season or pack to map. This script uses Sonarr's API to scan a staging folder, show the episode matches Sonarr found, and then submit the import in one step.

## What it does

- Connects to Sonarr's v3 API
- Resolves a series name automatically or from `--series` / `--series-id`
- Scans a staging folder with Sonarr's manual import endpoint
- Prints a dry-run table with file, episode mapping, quality, size, and rejections
- Imports all matched files with one command
- Handles multi-episode files in the output table
- Falls back when Sonarr returns files outside the requested folder for `manualimport?seriesId=...`

## Requirements

- Python 3.9+
- A reachable Sonarr instance with API access
- The folder you pass must be visible to Sonarr using Sonarr's filesystem path conventions

## Install

```bash
git clone https://github.com/<you>/sonarr-import.git
cd sonarr-import
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuration

Set these environment variables or pass them on the command line:

- `SONARR_URL`
- `SONARR_API_KEY`

If `python-dotenv` is installed, the script will also load them from a local `.env` file automatically.

Example:

```bash
cp .env.example .env
```

```dotenv
SONARR_URL=http://localhost:8989
SONARR_API_KEY=your_api_key_here
```

## Usage

```bash
python3 sonarr_import.py <folder> [--series "Show Name"] [--series-id 123] \
  [--url http://localhost:8989] [--api-key KEY] \
  [--import-mode move|copy] [--dry-run] [--yes]
```

### Arguments

| Argument | Description |
| --- | --- |
| `<folder>` | Path to the staging folder Sonarr should scan |
| `--series` | Series title to match in Sonarr |
| `--series-id` | Sonarr series ID, skipping fuzzy title matching |
| `--url` | Sonarr base URL. Defaults to `SONARR_URL` or `http://localhost:8989` |
| `--api-key` | Sonarr API key. Defaults to `SONARR_API_KEY` |
| `--import-mode` | `move` or `copy`. Default is `move` |
| `--dry-run` | Show matches without importing |
| `--yes` | Skip the confirmation prompt |

## Examples

Dry run a folder before importing:

```bash
python3 sonarr_import.py "/data/torrents/Lost S03" --series "Lost" --dry-run
```

Import everything Sonarr matched:

```bash
python3 sonarr_import.py "/data/torrents/Lost S03" --series "Lost" --yes
```

Use an explicit series ID:

```bash
python3 sonarr_import.py "/data/torrents/My Show Season 2" --series-id 76 --dry-run
```

Copy instead of move:

```bash
python3 sonarr_import.py "/data/torrents/My Show Season 2" --series "My Show" --import-mode copy --yes
```

## Notes and limitations

- Pass the path that Sonarr can see, not necessarily the path your local machine sees.
- If Sonarr is running in Docker, use the container-visible path.
- Sonarr's metadata source may disagree with disc, scene, or broadcast numbering. Combined or split episodes sometimes need renaming or merging first.
- The script relies on Sonarr's own manual import parsing. It does not do custom episode detection from media files.
- Unmatched or rejected files are listed separately and are not included in the import payload.

## Development

Run tests with:

```bash
pytest
```

## License

MIT
