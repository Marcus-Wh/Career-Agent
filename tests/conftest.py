import pytest
import sqlite3
from career.db import get_connection, create_schema

@pytest.fixture
def db():
    conn = get_connection(":memory:")
    create_schema(conn)
    yield conn
    conn.close()

@pytest.fixture
def sample_job():
    return {
        "id": "test:001",
        "title": "Cloud Support Engineer",
        "company": "Acme Corp",
        "location": "Remote",
        "remote": True,
        "salary_min": 100000,
        "salary_max": 130000,
        "seniority": "entry",
        "description": "Requires CompTIA A+ and AZ-900. Remote position.",
        "posted_at": "2026-04-30",
        "source": "test",
        "url": "https://example.com/job/001",
        "status": "new",
        "embedding": None,
        "fit_score": None,
        "last_fetched": "2026-04-30",
    }

@pytest.fixture
def sample_profile():
    return {
        "name": "Test User",
        "location": "Remote",
        "remote_preference": "remote_first",
        "salary_min": 80000,
        "certifications": ["CompTIA A+", "CompTIA Network+", "AZ-900"],
        "skills": ["networking", "Linux administration", "Azure fundamentals"],
        "target_roles": ["Cloud Support Engineer", "Systems Administrator"],
        "experience": [
            {
                "role": "IT Technician",
                "domain": "infrastructure",
                "years": 3,
                "transferable": ["team leadership", "diagnostics"],
            }
        ],
        "constraints": ["No visa sponsorship required"],
    }
