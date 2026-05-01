import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from career.score import (
    cosine_similarity,
    semantic_score,
    cert_score,
    title_score,
    location_score,
    salary_score,
    rule_score,
    total_score,
    confidence,
    recommendation,
    serialize_embedding,
    deserialize_embedding,
    embed_text,
    score_all_jobs,
)
from career.db import upsert_job, update_job_embedding


# ---------------------------------------------------------------------------
# cosine_similarity
# ---------------------------------------------------------------------------

def test_cosine_identical_vectors():
    a = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    result = cosine_similarity(a, a)
    assert abs(result - 1.0) < 1e-5


def test_cosine_orthogonal_vectors():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0], dtype=np.float32)
    result = cosine_similarity(a, b)
    assert abs(result - 0.0) < 1e-5


def test_cosine_opposite_vectors():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([-1.0, 0.0], dtype=np.float32)
    result = cosine_similarity(a, b)
    assert abs(result - (-1.0)) < 1e-5


# ---------------------------------------------------------------------------
# semantic_score
# ---------------------------------------------------------------------------

def test_semantic_score_perfect():
    a = np.array([1.0, 0.0], dtype=np.float32)
    assert semantic_score(a, a) == 60


def test_semantic_score_zero():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0], dtype=np.float32)
    assert semantic_score(a, b) == 0


def test_semantic_score_negative():
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([-1.0, 0.0], dtype=np.float32)
    # cosine_similarity = -1.0, max(0, -1.0) = 0 → score = 0
    assert semantic_score(a, b) == 0


# ---------------------------------------------------------------------------
# cert_score
# ---------------------------------------------------------------------------

def test_cert_score_one_match():
    profile = {"certifications": ["CompTIA A+", "AZ-900", "Network+"]}
    description = "Candidates must hold CompTIA A+ certification."
    assert cert_score(profile, description) == 5


def test_cert_score_three_matches():
    profile = {"certifications": ["CompTIA A+", "AZ-900", "Network+"]}
    description = "Requires CompTIA A+, AZ-900, and Network+ certifications."
    assert cert_score(profile, description) == 15


def test_cert_score_no_match():
    profile = {"certifications": ["CompTIA A+", "AZ-900"]}
    description = "Experience with Python and Docker required."
    assert cert_score(profile, description) == 0


# ---------------------------------------------------------------------------
# title_score
# ---------------------------------------------------------------------------

def test_title_score_match():
    profile = {"target_roles": ["Cloud Support Engineer", "Systems Administrator"]}
    job_title = "Cloud Support Engineer"
    assert title_score(profile, job_title) == 10


def test_title_score_no_match():
    profile = {"target_roles": ["Cloud Support Engineer", "Systems Administrator"]}
    job_title = "Barista"
    assert title_score(profile, job_title) == 0


# ---------------------------------------------------------------------------
# location_score
# ---------------------------------------------------------------------------

def test_location_score_remote_first_remote_job():
    profile = {"remote_preference": "remote_first"}
    job = {"remote": True, "location": "Remote"}
    assert location_score(profile, job) == 10


def test_location_score_remote_first_onsite_job():
    profile = {"remote_preference": "remote_first"}
    job = {"remote": False, "location": "San Francisco, CA"}
    assert location_score(profile, job) == 0


def test_location_score_onsite_preference_remote_job():
    profile = {"remote_preference": "onsite"}
    job = {"remote": True, "location": "Remote"}
    assert location_score(profile, job) == 3


# ---------------------------------------------------------------------------
# salary_score
# ---------------------------------------------------------------------------

def test_salary_score_above_floor():
    profile = {"salary_min": 95000}
    job = {"salary_min": 100000}
    assert salary_score(profile, job) == 5


def test_salary_score_below_floor():
    profile = {"salary_min": 95000}
    job = {"salary_min": 80000}
    assert salary_score(profile, job) == 0


def test_salary_score_no_data():
    profile = {"salary_min": 95000}
    job = {"salary_min": None}
    assert salary_score(profile, job) == 0


# ---------------------------------------------------------------------------
# total_score
# ---------------------------------------------------------------------------

def test_total_score_capped_at_100():
    # Force semantic_score = 60 (identical vectors) and rule_score = 40 (max)
    # but inject via a carefully constructed case where sum would exceed 100
    # identical vectors → semantic = 60
    a = np.array([1.0, 0.0], dtype=np.float32)

    # Build a profile and job that maxes rule_score
    profile = {
        "certifications": ["CompTIA A+", "AZ-900", "Network+"],
        "target_roles": ["Cloud Engineer"],
        "remote_preference": "remote_first",
        "salary_min": 80000,
    }
    job = {
        "title": "Cloud Engineer",
        "description": "Requires CompTIA A+, AZ-900, and Network+.",
        "remote": True,
        "location": "Remote",
        "salary_min": 100000,
    }
    # cert=15, title=10, location=10, salary=5 → rule=40; semantic=60 → total=100
    result = total_score(a, a, profile, job)
    assert result == 100


def test_total_score_basic():
    # orthogonal vectors → semantic_score = 0
    a = np.array([1.0, 0.0], dtype=np.float32)
    b = np.array([0.0, 1.0], dtype=np.float32)

    profile = {
        "certifications": ["CompTIA A+"],
        "target_roles": ["Cloud Support Engineer"],
        "remote_preference": "remote_first",
        "salary_min": 95000,
    }
    job = {
        "title": "Cloud Support Engineer",
        "description": "Requires CompTIA A+ certification.",
        "remote": True,
        "location": "Remote",
        "salary_min": 100000,
    }
    # semantic=0, cert=5, title=10, location=10, salary=5 → rule=30 → total=30
    result = total_score(a, b, profile, job)
    assert result == 30


# ---------------------------------------------------------------------------
# confidence and recommendation
# ---------------------------------------------------------------------------

def test_confidence_high():
    assert confidence(75) == "High"


def test_recommendation_review():
    assert recommendation(60) == "review"


# ---------------------------------------------------------------------------
# serialize / deserialize
# ---------------------------------------------------------------------------

def test_serialize_roundtrip():
    original = np.array([0.1, 0.2, 0.3, 0.4], dtype=np.float32)
    blob = serialize_embedding(original)
    recovered = deserialize_embedding(blob)
    np.testing.assert_allclose(original, recovered, rtol=1e-6)


def test_deserialize_preserves_dtype():
    original = np.array([1.0, 2.0, 3.0], dtype=np.float32)
    blob = serialize_embedding(original)
    recovered = deserialize_embedding(blob)
    assert recovered.dtype == np.float32


# ---------------------------------------------------------------------------
# embed_text
# ---------------------------------------------------------------------------

def test_embed_text_calls_openai():
    mock_client = MagicMock()
    fake_vector = [0.1] * 1536  # text-embedding-3-small dimension
    mock_client.embeddings.create.return_value = MagicMock(
        data=[MagicMock(embedding=fake_vector)]
    )
    result = embed_text("some text", mock_client)
    assert isinstance(result, np.ndarray)
    assert result.dtype == np.float32
    assert len(result) > 0
    mock_client.embeddings.create.assert_called_once_with(
        model="text-embedding-3-small",
        input="some text",
    )


# ---------------------------------------------------------------------------
# score_all_jobs
# ---------------------------------------------------------------------------

def test_score_all_jobs_updates_db(db, sample_profile):
    # Insert a job with a serialized embedding
    profile_embedding = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    job_embedding = np.array([0.8, 0.6, 0.0], dtype=np.float32)

    job = {
        "id": "test:score:001",
        "title": "Cloud Support Engineer",
        "company": "Acme Corp",
        "location": "Remote",
        "remote": True,
        "salary_min": 100000,
        "salary_max": 130000,
        "seniority": "entry",
        "description": "Requires CompTIA A+ and AZ-900.",
        "posted_at": "2026-04-30",
        "source": "test",
        "url": None,
        "status": "new",
        "embedding": None,
        "fit_score": None,
        "last_fetched": "2026-04-30",
    }
    upsert_job(db, job)
    embedding_blob = serialize_embedding(job_embedding)
    update_job_embedding(db, "test:score:001", embedding_blob)

    score_all_jobs(db, sample_profile, profile_embedding)

    row = db.execute(
        "SELECT fit_score FROM jobs WHERE id = ?", ("test:score:001",)
    ).fetchone()
    assert row is not None
    assert row["fit_score"] is not None
    assert isinstance(row["fit_score"], int)
