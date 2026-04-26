# tests/test_cli.py
import pytest

from sonarr_import import parse_args


def test_cli_help_exits_zero():
    with pytest.raises(SystemExit) as exc_info:
        parse_args(["--help"])
    assert exc_info.value.code == 0


def test_cli_missing_folder_exits_nonzero():
    with pytest.raises(SystemExit) as exc_info:
        parse_args([])
    assert exc_info.value.code != 0


def test_cli_parses_all_arguments():
    args = parse_args([
        "/tmp/test",
        "--series", "Breaking Bad",
        "--url", "http://myhost:8989",
        "--api-key", "abc123",
        "--import-mode", "copy",
        "--dry-run", "--yes",
    ])
    assert args.folder == "/tmp/test"
    assert args.series == "Breaking Bad"
    assert args.url == "http://myhost:8989"
    assert args.api_key == "abc123"
    assert args.import_mode == "copy"
    assert args.dry_run is True
    assert args.yes is True
