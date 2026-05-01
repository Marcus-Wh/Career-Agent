// renderer/jobs.js
let currentRowId = null
let showDismissed = false

// ── Helpers ───────────────────────────────────────────────────────────────────

function escHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function salaryStr(job) {
  if (job.salary_min && job.salary_max)
    return `$${job.salary_min.toLocaleString()} – $${job.salary_max.toLocaleString()}`
  if (job.salary_min) return `$${job.salary_min.toLocaleString()}+`
  return '—'
}

function scoreColor(score) {
  if (score >= 70) return 'green'
  if (score >= 50) return 'yellow'
  return 'dim'
}

function confidence(score) {
  if (score >= 70) return 'High'
  if (score >= 50) return 'Medium'
  return 'Low'
}

function recommendation(score) {
  if (score >= 70) return 'apply'
  if (score >= 50) return 'review'
  return 'skip'
}

// ── Stats ─────────────────────────────────────────────────────────────────────

async function loadStats() {
  const stats = await window.api.getStats()
  document.getElementById('stat-total').textContent = stats.total
  document.getElementById('stat-apply').textContent = stats.apply
  document.getElementById('stat-review').textContent = stats.review
  document.getElementById('stat-skip').textContent = stats.skip
  document.getElementById('stat-applied').textContent = stats.applied
}

// ── Job list ──────────────────────────────────────────────────────────────────

async function loadJobs() {
  const jobs = await window.api.getJobs(showDismissed)
  const tbody = document.getElementById('job-tbody')
  const empty = document.getElementById('job-empty')
  const table = document.getElementById('job-table')

  if (jobs.length === 0) {
    table.classList.add('hidden')
    empty.classList.remove('hidden')
    return
  }

  table.classList.remove('hidden')
  empty.classList.add('hidden')
  tbody.innerHTML = ''

  jobs.forEach(job => {
    const score = job.fit_score || 0
    const color = scoreColor(score)
    const status = job.status || 'new'
    const tr = document.createElement('tr')
    tr.dataset.rowid = job.rowid
    if (currentRowId === job.rowid) tr.classList.add('selected')

    tr.innerHTML = `
      <td>${job.rowid}</td>
      <td class="${color}">${score}</td>
      <td class="${color}">${confidence(score)}</td>
      <td class="${color}">${recommendation(score)}</td>
      <td class="status-${status}">${escHtml(status)}</td>
      <td>${escHtml(job.title)}</td>
      <td>${escHtml(job.company)}</td>
      <td>${escHtml(job.location) || '—'}</td>
      <td>${salaryStr(job)}</td>
    `
    tr.addEventListener('click', () => openDetail(job.rowid))
    tbody.appendChild(tr)
  })
}

async function refresh() {
  await Promise.all([loadStats(), loadJobs()])
}

// ── Detail panel ──────────────────────────────────────────────────────────────

async function openDetail(rowid) {
  currentRowId = rowid
  const job = await window.api.getJobById(rowid)
  if (!job) return

  const score = job.fit_score || 0
  const color = scoreColor(score)

  document.getElementById('detail-title').textContent = job.title
  document.getElementById('detail-company').textContent =
    `${job.company}  ·  ${job.location || 'Location not listed'}`

  document.getElementById('detail-meta').innerHTML = `
    <p>Salary: ${salaryStr(job)}</p>
    <p>Remote: ${job.remote ? 'Yes' : 'No'}  ·  Seniority: ${escHtml(job.seniority) || '—'}</p>
    <p>Source: ${escHtml(job.source)}  ·  Posted: ${escHtml(job.posted_at) || '—'}</p>
    <p>Status: ${escHtml(job.status) || 'new'}</p>
    <p class="${color}">Score: ${score} — ${confidence(score)} confidence — ${recommendation(score)}</p>
  `

  document.getElementById('detail-description').textContent =
    job.description || 'No description available.'

  const openBtn = document.getElementById('detail-open')
  openBtn.disabled = !job.url
  openBtn.title = job.url ? '' : 'No URL available for this listing'

  document.getElementById('detail-panel').classList.remove('hidden')

  // Highlight selected row
  document.querySelectorAll('#job-tbody tr').forEach(tr =>
    tr.classList.toggle('selected', parseInt(tr.dataset.rowid) === rowid)
  )
}

function closeDetail() {
  currentRowId = null
  document.getElementById('detail-panel').classList.add('hidden')
  document.querySelectorAll('#job-tbody tr').forEach(tr => tr.classList.remove('selected'))
}

// ── Log area ──────────────────────────────────────────────────────────────────

function showLog() {
  const area = document.getElementById('log-area')
  document.getElementById('log-output').textContent = ''
  area.classList.remove('hidden')
}

function appendLog(line) {
  const el = document.getElementById('log-output')
  el.textContent += line + '\n'
  el.scrollTop = el.scrollHeight
}

function hideLogDelayed() {
  setTimeout(() => document.getElementById('log-area').classList.add('hidden'), 2500)
}

// ── Wiring ────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', async () => {
  window.api.onEnvWarning(missing => {
    const banner = document.getElementById('env-warning')
    banner.textContent = `Missing env vars: ${missing.join(', ')} — some features disabled`
    banner.classList.remove('hidden')
    if (missing.includes('ADZUNA_APP_ID') || missing.includes('ADZUNA_APP_KEY') || missing.includes('JSEARCH_API_KEY')) {
      document.getElementById('btn-fetch').disabled = true
    }
    if (missing.includes('OPENAI_API_KEY')) {
      document.getElementById('btn-score').disabled = true
    }
  })

  await refresh()

  // Detail panel close
  document.getElementById('detail-close').addEventListener('click', closeDetail)
  document.addEventListener('keydown', e => { if (e.key === 'Escape') closeDetail() })

  // Show dismissed toggle
  document.getElementById('show-dismissed').addEventListener('change', e => {
    showDismissed = e.target.checked
    loadJobs()
  })

  // Fetch button
  document.getElementById('btn-fetch').addEventListener('click', async () => {
    const btn = document.getElementById('btn-fetch')
    btn.disabled = true
    showLog()
    try { await window.api.runFetch() } finally { btn.disabled = false }
  })

  // Score button
  document.getElementById('btn-score').addEventListener('click', async () => {
    const btn = document.getElementById('btn-score')
    btn.disabled = true
    showLog()
    try { await window.api.runScore() } finally { btn.disabled = false }
  })

  // Detail actions
  document.getElementById('detail-apply').addEventListener('click', async () => {
    if (!currentRowId) return
    await window.api.applyJob(currentRowId)
    closeDetail()
    await refresh()
  })

  document.getElementById('detail-dismiss').addEventListener('click', async () => {
    if (!currentRowId) return
    await window.api.dismissJob(currentRowId)
    closeDetail()
    await refresh()
  })

  document.getElementById('detail-open').addEventListener('click', () => {
    if (currentRowId) window.api.openJob(currentRowId)
  })

  // Progress streaming
  window.api.onFetchProgress(line => appendLog(line))
  window.api.onFetchDone(async () => { hideLogDelayed(); await refresh() })
  window.api.onScoreProgress(line => appendLog(line))
  window.api.onScoreDone(async () => { hideLogDelayed(); await refresh() })
})
