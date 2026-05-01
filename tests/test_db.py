from career.db import upsert_job, get_job_by_rowid, get_all_jobs, update_job_score, update_job_status, drop_stale_jobs

def test_upsert_and_retrieve(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Cloud Support Engineer"

def test_upsert_is_idempotent(db, sample_job):
    upsert_job(db, sample_job)
    upsert_job(db, sample_job)
    assert len(get_all_jobs(db)) == 1

def test_upsert_updates_last_fetched(db, sample_job):
    upsert_job(db, sample_job)
    updated = dict(sample_job)
    updated["last_fetched"] = "2026-05-01"
    upsert_job(db, updated)
    jobs = get_all_jobs(db)
    assert jobs[0]["last_fetched"] == "2026-05-01"

def test_get_job_by_rowid(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    rowid = jobs[0]["rowid"]
    job = get_job_by_rowid(db, rowid)
    assert job["title"] == "Cloud Support Engineer"

def test_get_job_by_rowid_missing(db):
    assert get_job_by_rowid(db, 999) is None

def test_update_job_score(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    job_id = jobs[0]["id"]
    update_job_score(db, job_id, 82)
    updated = get_all_jobs(db)
    assert updated[0]["fit_score"] == 82

def test_drop_stale_jobs(db, sample_job):
    stale = dict(sample_job)
    stale["last_fetched"] = "2020-01-01"
    upsert_job(db, stale)
    dropped = drop_stale_jobs(db, days=30)
    assert dropped == 1
    assert len(get_all_jobs(db)) == 0

def test_update_job_status(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    update_job_status(db, jobs[0]["id"], "applied")
    updated = get_all_jobs(db)
    assert updated[0]["status"] == "applied"

def test_dismissed_jobs_hidden_by_default(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    update_job_status(db, jobs[0]["id"], "dismissed")
    assert len(get_all_jobs(db)) == 0
    assert len(get_all_jobs(db, include_dismissed=True)) == 1

def test_status_not_overwritten_on_upsert(db, sample_job):
    upsert_job(db, sample_job)
    jobs = get_all_jobs(db)
    update_job_status(db, jobs[0]["id"], "applied")
    upsert_job(db, sample_job)  # re-fetch same job
    updated = get_all_jobs(db)
    assert updated[0]["status"] == "applied"

def test_get_all_jobs_ordered_by_score(db, sample_job):
    job_a = dict(sample_job, id="test:001", fit_score=None)
    job_b = dict(sample_job, id="test:002", fit_score=None)
    upsert_job(db, job_a)
    upsert_job(db, job_b)
    from career.db import update_job_score
    update_job_score(db, "test:001", 50)
    update_job_score(db, "test:002", 80)
    jobs = get_all_jobs(db)
    assert jobs[0]["fit_score"] == 80
