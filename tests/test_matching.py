# tests/test_matching.py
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
