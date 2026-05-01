const Database = require('better-sqlite3')

let db = null

function init(dbPath) {
  if (!require('fs').existsSync(dbPath)) return  // DB created on first fetch
  db = new Database(dbPath)
}

function getJobs(includeDismissed = false) {
  if (!db) return []
  const query = includeDismissed
    ? 'SELECT rowid, * FROM jobs ORDER BY fit_score DESC'
    : "SELECT rowid, * FROM jobs WHERE status != 'dismissed' ORDER BY fit_score DESC"
  return db.prepare(query).all()
}

function getJobById(rowid) {
  if (!db) return null
  return db.prepare('SELECT rowid, * FROM jobs WHERE rowid = ?').get(rowid) || null
}

function reinit(dbPath) {
  if (db) db.close()
  db = null
  init(dbPath)
}

module.exports = { init, reinit, getJobs, getJobById }
