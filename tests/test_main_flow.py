# tests/test_main_flow.py
from unittest.mock import patch, MagicMock

from sonarr_import import run_import

SERIES_LIST = [
    {"id": 5, "title": "Breaking Bad", "path": "/tv/Breaking Bad"},
]

SCAN_RESPONSE = [
    {
        "id": 1,
        "path": "/downloads/Breaking Bad/Breaking.Bad.S01E01.mkv",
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

FALLBACK_SCAN_RESPONSE = [
    SCAN_RESPONSE[0],
    {
        "id": 2,
        "path": "/downloads/Breaking Bad/Some.Other.Show.S01E01.mkv",
        "relativePath": "Some.Other.Show.S01E01.mkv",
        "name": "Some.Other.Show.S01E01.mkv",
        "size": 1400000000,
        "series": {"id": 999, "title": "Some Other Show"},
        "seasonNumber": 1,
        "episodes": [{"id": 99, "seasonNumber": 1, "episodeNumber": 1, "title": "Pilot"}],
        "quality": {"quality": {"id": 7, "name": "Bluray-1080p"}, "revision": {"version": 1, "real": 0}},
        "languages": [{"id": 1, "name": "English"}],
        "rejections": [],
        "releaseGroup": "",
        "indexerFlags": 0,
        "releaseType": "singleEpisode",
    },
]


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

    @patch("sonarr_import.SonarrClient")
    def test_fallback_filters_out_other_series(self, MockClient):
        client = MockClient.return_value
        client.get_series.return_value = SERIES_LIST
        client.get_manual_import.side_effect = [
            [{**SCAN_RESPONSE[0], "path": "/tv/Breaking Bad/Season 01/Breaking.Bad.S01E01.mkv"}],
            FALLBACK_SCAN_RESPONSE,
        ]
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

        client.get_manual_import.assert_any_call("/downloads/Breaking Bad", series_id=5)
        client.get_manual_import.assert_any_call("/downloads/Breaking Bad")
        payload = client.execute_command.call_args.args[0]
        assert [item["seriesId"] for item in payload["files"]] == [5]
