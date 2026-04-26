# tests/test_import_execute.py
from unittest.mock import patch, MagicMock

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
