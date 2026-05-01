function computeStats(jobs) {
  return {
    total: jobs.length,
    apply: jobs.filter(j => (j.fit_score || 0) >= 70).length,
    review: jobs.filter(j => (j.fit_score || 0) >= 50 && (j.fit_score || 0) < 70).length,
    skip: jobs.filter(j => (j.fit_score || 0) < 50).length,
    applied: jobs.filter(j => j.status === 'applied').length,
  }
}

module.exports = { computeStats }
