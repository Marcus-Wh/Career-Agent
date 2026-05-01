import pytest
from pathlib import Path
from career.profile import load_profile, validate_profile, profile_to_text

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_load_profile_returns_dict():
    profile = load_profile(FIXTURES_DIR / "profile.yaml")
    assert isinstance(profile, dict)
    assert "name" in profile


def test_load_profile_missing_file():
    with pytest.raises(FileNotFoundError):
        load_profile("nonexistent.yaml")


def test_validate_profile_passes_valid(sample_profile):
    # Should not raise
    validate_profile(sample_profile)


def test_validate_profile_missing_field(sample_profile):
    profile = dict(sample_profile)
    del profile["certifications"]
    with pytest.raises(ValueError):
        validate_profile(profile)


def test_profile_to_text_contains_certs(sample_profile):
    text = profile_to_text(sample_profile)
    assert "CompTIA A+" in text


def test_profile_to_text_contains_target_roles(sample_profile):
    text = profile_to_text(sample_profile)
    assert "Cloud Support Engineer" in text
