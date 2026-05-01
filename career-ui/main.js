const { app, BrowserWindow, ipcMain, shell } = require('electron')
const { spawn } = require('child_process')
const path = require('path')

const db = require('./lib/db')
const { computeStats } = require('./lib/stats')
const { getProfile, saveProfile } = require('./lib/profileYaml')

// career-ui/ sits one level inside the repo root where career.db and profile.yaml live
const PROJECT_ROOT = path.join(__dirname, '..')
const DB_PATH = path.join(PROJECT_ROOT, 'career.db')
const PROFILE_PATH = path.join(PROJECT_ROOT, 'profile.yaml')

let win

function checkEnvVars() {
  const required = ['ADZUNA_APP_ID', 'ADZUNA_APP_KEY', 'JSEARCH_API_KEY', 'OPENAI_API_KEY']
  try {
    const dotenv = require('fs').readFileSync(
      path.join(PROJECT_ROOT, '.env'), 'utf8'
    )
    dotenv.split('\n').forEach(line => {
      const [key, ...rest] = line.split('=')
      if (key && rest.length && !process.env[key.trim()]) {
        process.env[key.trim()] = rest.join('=').trim()
      }
    })
  } catch {}

  const missing = required.filter(k => !process.env[k])
  if (missing.length) {
    win.webContents.once('did-finish-load', () => {
      win.webContents.send('env:warning', missing)
    })
  }
}

function createWindow() {
  win = new BrowserWindow({
    width: 1400,
    height: 900,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  })
  checkEnvVars()
  win.loadFile(path.join(__dirname, 'renderer', 'index.html'))
  db.init(DB_PATH)
}

// ── Display channels ──────────────────────────────────────────────────────────

ipcMain.handle('jobs:getAll', (_, includeDismissed) => {
  return db.getJobs(includeDismissed)
})

ipcMain.handle('jobs:getById', (_, rowid) => {
  return db.getJobById(rowid)
})

ipcMain.handle('stats:get', () => {
  return computeStats(db.getJobs(true))
})

ipcMain.handle('profile:get', () => {
  try { return getProfile(PROFILE_PATH) } catch { return null }
})

// ── Mutations ─────────────────────────────────────────────────────────────────

function runCommand(args) {
  return new Promise((resolve, reject) => {
    const proc = spawn('uv', args, { cwd: PROJECT_ROOT })
    const errLines = []
    proc.stderr.on('data', d => errLines.push(d.toString()))
    proc.on('close', code =>
      code === 0 ? resolve() : reject(new Error(`exit ${code}: ${errLines.join('')}`))
    )
  })
}

ipcMain.handle('jobs:apply', async (_, rowid) => {
  try {
    await runCommand(['run', 'career', 'apply', String(rowid)])
    db.reinit(DB_PATH)
    return { success: true }
  } catch (err) {
    return { success: false, error: err.message }
  }
})

ipcMain.handle('jobs:dismiss', async (_, rowid) => {
  try {
    await runCommand(['run', 'career', 'dismiss', String(rowid)])
    db.reinit(DB_PATH)
    return { success: true }
  } catch (err) {
    return { success: false, error: err.message }
  }
})

ipcMain.handle('jobs:open', async (_, rowid) => {
  const job = db.getJobById(rowid)
  if (job?.url) { await shell.openExternal(job.url); return true }
  return false
})

ipcMain.handle('profile:save', (_, data) => {
  try {
    saveProfile(PROFILE_PATH, data)
    return true
  } catch {
    return false
  }
})

// ── Streaming operations ──────────────────────────────────────────────────────

function runStreaming(command) {
  return new Promise((resolve) => {
    const proc = spawn('uv', ['run', 'career', command], {
      cwd: PROJECT_ROOT,
      env: { ...process.env },
    })

    const send = (channel, payload) => {
      if (!win || win.isDestroyed()) return
      win.webContents.send(channel, payload)
    }

    proc.stdout.on('data', data => {
      data.toString().split('\n').filter(Boolean).forEach(line => {
        send(`${command}:progress`, line)
      })
    })

    proc.stderr.on('data', data => {
      data.toString().split('\n').filter(Boolean).forEach(line => {
        send(`${command}:progress`, `ERROR: ${line}`)
      })
    })

    proc.on('close', code => {
      db.reinit(DB_PATH)
      send(`${command}:done`, { success: code === 0 })
      resolve({ success: code === 0 })
    })
  })
}

ipcMain.handle('fetch:run', () => runStreaming('fetch'))
ipcMain.handle('score:run', () => runStreaming('score'))

// ── App lifecycle ─────────────────────────────────────────────────────────────

app.whenReady().then(createWindow)
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit() })
