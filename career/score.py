import numpy as np
from career.db import get_all_jobs, update_job_score


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Return cosine similarity between two 1-D float32 arrays. Range [-1, 1]."""
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def semantic_score(profile_embedding: np.ndarray, job_embedding: np.ndarray) -> int:
    """Scale cosine similarity to 0–60 integer points.
    Formula: round(max(0, similarity) * 60)
    similarity of 1.0 → 60, 0.0 → 0, negative → 0
    """
    sim = cosine_similarity(profile_embedding, job_embedding)
    return round(max(0.0, sim) * 60)


def cert_score(profile: dict, job_description: str) -> int:
    """Count how many certs from profile['certifications'] appear in job_description (case-insensitive).
    Scale to 0–15: min(count, 3) * 5  (1 cert=5, 2=10, 3+=15)
    """
    desc_lower = job_description.lower()
    count = sum(
        1 for cert in profile.get("certifications", [])
        if cert.lower() in desc_lower
    )
    return min(count, 3) * 5


def title_score(profile: dict, job_title: str) -> int:
    """Fuzzy match job_title against each role in profile['target_roles'].
    Use simple substring match (case-insensitive): any target_role word appearing in job_title.
    Return 10 if any match, 0 otherwise.
    """
    title_lower = job_title.lower()
    for role in profile.get("target_roles", []):
        for word in role.lower().split():
            if word in title_lower:
                return 10
    return 0


def location_score(profile: dict, job: dict) -> int:
    """Score based on remote preference and job's remote field.
    remote_first or remote_only: remote job → 10, hybrid → 5, onsite → 0
    hybrid preference: hybrid → 10, remote → 7, onsite → 3
    onsite preference: onsite → 10, hybrid → 5, remote → 3
    If job['remote'] is True, treat as remote. Otherwise onsite.
    """
    pref = profile.get("remote_preference", "onsite").lower()
    is_remote = bool(job.get("remote", False))
    location = (job.get("location") or "").lower()
    is_hybrid = "hybrid" in location

    if pref in ("remote_first", "remote_only"):
        if is_remote:
            return 10
        if is_hybrid:
            return 5
        return 0
    elif pref == "hybrid":
        if is_hybrid:
            return 10
        if is_remote:
            return 7
        return 3
    else:  # onsite
        if not is_remote and not is_hybrid:
            return 10
        if is_hybrid:
            return 5
        return 3


def salary_score(profile: dict, job: dict) -> int:
    """Return 5 if job salary data is present AND job['salary_min'] >= profile['salary_min'].
    Return 0 if salary data missing or below floor.
    """
    job_salary = job.get("salary_min")
    profile_floor = profile.get("salary_min", 0)
    if job_salary is None:
        return 0
    return 5 if job_salary >= profile_floor else 0


def rule_score(profile: dict, job: dict) -> int:
    """Sum of cert_score + title_score + location_score + salary_score. Max 40."""
    description = job.get("description", "")
    title = job.get("title", "")
    total = (
        cert_score(profile, description)
        + title_score(profile, title)
        + location_score(profile, job)
        + salary_score(profile, job)
    )
    return min(total, 40)


def total_score(
    profile_embedding: np.ndarray,
    job_embedding: np.ndarray,
    profile: dict,
    job: dict,
) -> int:
    """semantic_score + rule_score, capped at 100."""
    sem = semantic_score(profile_embedding, job_embedding)
    rules = rule_score(profile, job)
    return min(sem + rules, 100)


def confidence(score: int) -> str:
    """Return 'High' if score >= 70, 'Medium' if 50-69, 'Low' if < 50."""
    if score >= 70:
        return "High"
    if score >= 50:
        return "Medium"
    return "Low"


def recommendation(score: int) -> str:
    """Return 'apply' if score >= 70, 'review' if 50-69, 'skip' if < 50."""
    if score >= 70:
        return "apply"
    if score >= 50:
        return "review"
    return "skip"


def serialize_embedding(embedding: np.ndarray) -> bytes:
    """Serialize numpy float32 array to bytes for SQLite BLOB storage."""
    return embedding.astype(np.float32).tobytes()


def deserialize_embedding(blob: bytes) -> np.ndarray:
    """Deserialize bytes from SQLite back to numpy float32 array."""
    return np.frombuffer(blob, dtype=np.float32)


def score_all_jobs(conn, profile: dict, profile_embedding: np.ndarray) -> None:
    """For each job in db with a non-null embedding:
    1. Deserialize job embedding
    2. Compute total_score
    3. Update fit_score in db via update_job_score(conn, job['id'], score)
    """
    jobs = get_all_jobs(conn)
    for job in jobs:
        if job.get("embedding") is None:
            continue
        job_embedding = deserialize_embedding(job["embedding"])
        score = total_score(profile_embedding, job_embedding, profile, job)
        update_job_score(conn, job["id"], score)


def embed_text(text: str, client) -> np.ndarray:
    """Call OpenAI embeddings API (model: text-embedding-3-small).
    client is an openai.OpenAI instance.
    Returns float32 numpy array.
    """
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=text,
    )
    vector = response.data[0].embedding
    return np.array(vector, dtype=np.float32)
