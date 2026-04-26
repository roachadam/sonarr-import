# tests/test_sonarr_client.py
import json
from unittest.mock import patch, MagicMock

import requests
from sonarr_import import SonarrClient


def _mock_response(json_data, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.raise_for_status.return_value = None
    if status_code >= 400:
        resp.raise_for_status.side_effect = requests.HTTPError(f"HTTP {status_code}")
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
