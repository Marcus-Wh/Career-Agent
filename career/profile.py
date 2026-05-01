from pathlib import Path
import yaml


REQUIRED_FIELDS = ["name", "certifications", "skills", "target_roles", "salary_min"]


def load_profile(path: "str | Path" = "profile.yaml") -> dict:
    """Load and return profile.yaml as a dict. Raises FileNotFoundError if missing."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Profile file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def validate_profile(profile: dict) -> None:
    """Raise ValueError with a descriptive message if any required field is missing.

    Required fields: name, certifications, skills, target_roles, salary_min
    """
    missing = [field for field in REQUIRED_FIELDS if field not in profile]
    if missing:
        raise ValueError(f"Profile is missing required fields: {', '.join(missing)}")


def profile_to_text(profile: dict) -> str:
    """Convert profile dict to a plain-text string suitable for embedding.

    Includes: name, location, remote_preference, certifications, skills,
    target_roles, and transferable skills from experience.
    Output is deterministic — same input produces same output every time.
    """
    lines = []

    if "name" in profile:
        lines.append(f"name: {profile['name']}")
    if "location" in profile:
        lines.append(f"location: {profile['location']}")
    if "remote_preference" in profile:
        lines.append(f"remote_preference: {profile['remote_preference']}")
    if "salary_min" in profile:
        lines.append(f"salary_min: {profile['salary_min']}")

    if "certifications" in profile:
        lines.append(f"certifications: {', '.join(profile['certifications'])}")

    if "skills" in profile:
        lines.append(f"skills: {', '.join(profile['skills'])}")

    if "target_roles" in profile:
        lines.append(f"target_roles: {', '.join(profile['target_roles'])}")

    transferable = []
    for exp in profile.get("experience", []):
        transferable.extend(exp.get("transferable", []))
    if transferable:
        lines.append(f"transferable_skills: {', '.join(transferable)}")

    if "constraints" in profile:
        lines.append(f"constraints: {', '.join(profile['constraints'])}")

    return "\n".join(lines)
