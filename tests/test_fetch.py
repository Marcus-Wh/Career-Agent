"""Tests for career/fetch.py — all HTTP is mocked, no real API calls."""
import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from career.fetch import (
    deduplicate,
    fetch_adzuna,
    fetch_jsearch,
    infer_seniority,
    normalize_adzuna,
    normalize_jsearch,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_adzuna_raw(**overrides) -> dict:
    base = {
        'id': 'abc123',
        'title': 'Cloud Support Engineer',
        'company': {'display_name': 'Acme Corp'},
        'location': {'display_name': 'San Francisco, CA'},
        'salary_min': 80000.0,
        'salary_max': 110000.0,
        'description': 'Supports cloud infrastructure.',
        'created': '2024-01-15T00:00:00Z',
    }
    base.update(overrides)
    return base


def _make_jsearch_raw(**overrides) -> dict:
    base = {
        'job_id': 'xyz789',
        'job_title': 'Systems Administrator',
        'employer_name': 'Beta LLC',
        'job_city': 'Austin',
        'job_state': 'TX',
        'job_is_remote': False,
        'job_min_salary': 85000,
        'job_max_salary': 115000,
        'job_description': 'Manage on-prem and cloud servers.',
        'job_posted_at_datetime_utc': '2024-01-20T00:00:00',
    }
    base.update(overrides)
    return base


def _mock_httpx_response(payload: dict, status_code: int = 200) -> MagicMock:
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.json.return_value = payload
    mock_resp.raise_for_status = MagicMock()  # no-op by default
    return mock_resp


# ---------------------------------------------------------------------------
# normalize_adzuna
# ---------------------------------------------------------------------------

def test_normalize_adzuna_basic():
    raw = _make_adzuna_raw()
    result = normalize_adzuna(raw)
    assert result is not None
    assert result['id'] == 'adzuna:abc123'
    assert result['title'] == 'Cloud Support Engineer'
    assert result['company'] == 'Acme Corp'
    assert result['location'] == 'San Francisco, CA'
    assert result['remote'] is False
    assert result['salary_min'] == 80000
    assert result['salary_max'] == 110000
    assert result['source'] == 'adzuna'
    assert result['embedding'] is None
    assert result['fit_score'] is None
    assert result['posted_at'] == '2024-01-15'
    assert result['description'] == 'Supports cloud infrastructure.'


def test_normalize_adzuna_missing_title():
    raw = _make_adzuna_raw(title='')
    assert normalize_adzuna(raw) is None


def test_normalize_adzuna_missing_description():
    raw = _make_adzuna_raw(description='')
    assert normalize_adzuna(raw) is None


def test_normalize_adzuna_remote_detection():
    raw = _make_adzuna_raw(location={'display_name': 'Remote - USA'})
    result = normalize_adzuna(raw)
    assert result is not None
    assert result['remote'] is True


def test_normalize_adzuna_salary_none():
    raw = _make_adzuna_raw()
    del raw['salary_min']
    del raw['salary_max']
    result = normalize_adzuna(raw)
    assert result is not None
    assert result['salary_min'] is None
    assert result['salary_max'] is None


# ---------------------------------------------------------------------------
# normalize_jsearch
# ---------------------------------------------------------------------------

def test_normalize_jsearch_basic():
    raw = _make_jsearch_raw()
    result = normalize_jsearch(raw)
    assert result is not None
    assert result['id'] == 'jsearch:xyz789'
    assert result['title'] == 'Systems Administrator'
    assert result['company'] == 'Beta LLC'
    assert result['location'] == 'Austin, TX'
    assert result['remote'] is False
    assert result['salary_min'] == 85000
    assert result['salary_max'] == 115000
    assert result['source'] == 'jsearch'
    assert result['posted_at'] == '2024-01-20'
    assert result['description'] == 'Manage on-prem and cloud servers.'


def test_normalize_jsearch_missing_title():
    raw = _make_jsearch_raw(job_title='')
    assert normalize_jsearch(raw) is None


def test_normalize_jsearch_remote_flag():
    raw = _make_jsearch_raw(job_is_remote=True)
    result = normalize_jsearch(raw)
    assert result is not None
    assert result['remote'] is True


# ---------------------------------------------------------------------------
# infer_seniority
# ---------------------------------------------------------------------------

def test_infer_seniority_entry():
    assert infer_seniority('Junior Cloud Engineer') == 'entry'


def test_infer_seniority_senior():
    assert infer_seniority('Senior Systems Administrator') == 'senior'


def test_infer_seniority_unknown():
    assert infer_seniority('Cloud Support Engineer') == 'unknown'


def test_infer_seniority_lead():
    assert infer_seniority('Lead Network Engineer') == 'senior'


# ---------------------------------------------------------------------------
# deduplicate
# ---------------------------------------------------------------------------

def test_deduplicate_removes_dupes():
    jobs = [
        {'company': 'Acme Corp', 'title': 'Cloud Engineer', 'id': 'a:1'},
        {'company': 'Acme Corp', 'title': 'Cloud Engineer', 'id': 'a:2'},
    ]
    result = deduplicate(jobs)
    assert len(result) == 1
    assert result[0]['id'] == 'a:1'


def test_deduplicate_keeps_different():
    jobs = [
        {'company': 'Acme Corp', 'title': 'Cloud Engineer', 'id': 'a:1'},
        {'company': 'Acme Corp', 'title': 'Network Engineer', 'id': 'a:2'},
    ]
    result = deduplicate(jobs)
    assert len(result) == 2


# ---------------------------------------------------------------------------
# fetch_adzuna (mocked httpx)
# ---------------------------------------------------------------------------

def test_fetch_adzuna_returns_jobs():
    payload = {
        'results': [_make_adzuna_raw()]
    }
    mock_resp = _mock_httpx_response(payload)
    with patch('career.fetch.httpx.get', return_value=mock_resp) as mock_get:
        jobs = fetch_adzuna('Cloud Engineer', app_id='id', app_key='key')
    assert len(jobs) > 0
    assert jobs[0]['source'] == 'adzuna'
    mock_get.assert_called_once()


def test_fetch_adzuna_http_error():
    with patch('career.fetch.httpx.get', side_effect=httpx.HTTPError('connection failed')):
        jobs = fetch_adzuna('Cloud Engineer', app_id='id', app_key='key')
    assert jobs == []


# ---------------------------------------------------------------------------
# fetch_jsearch (mocked httpx)
# ---------------------------------------------------------------------------

def test_fetch_jsearch_returns_jobs():
    payload = {
        'data': [_make_jsearch_raw()]
    }
    mock_resp = _mock_httpx_response(payload)
    with patch('career.fetch.httpx.get', return_value=mock_resp) as mock_get:
        jobs = fetch_jsearch('Systems Administrator', api_key='key')
    assert len(jobs) > 0
    assert jobs[0]['source'] == 'jsearch'
    mock_get.assert_called_once()
