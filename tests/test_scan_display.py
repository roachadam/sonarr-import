# tests/test_scan_display.py
from unittest.mock import patch, MagicMock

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
