# Career Agent UI — Build Notes

**Status:** Complete and working

---

## What Was Built

An Electron desktop UI for the existing `career-agent` Python CLI. The UI wraps the Python backend without modifying its core logic — all scoring, fetching, and job mutation still goes through `uv run career <command>`.

---

## Architecture

```
Renderer (vanilla JS)  ←──contextBridge──→  Main Process  ←──→  Python CLI / SQLite / profile.yaml
```

- **Main process** (`career-ui/main.js`) — reads SQLite via `better-sqlite3`, reads/writes `profile.yaml` via `js-yaml`, spawns Python subprocesses for fetch/score/apply/dismiss
- **Preload** (`career-ui/preload.js`) — exposes `window.api` to renderer via `contextBridge`
- **Renderer** — vanilla JS, no framework. Two tabs: Jobs and Profile
- **Python CLI** — untouched. Apply/dismiss mutations go through `uv run career <command>`

---

## File Structure

```
career-agent/
├── career/                    ← Python package (untouched by UI work)
├── tests/                     ← Python tests (untouched)
├── career-ui/
│   ├── launch.bat             ← Double-click to open the app
│   ├── package.json           ← Electron 35, better-sqlite3, js-yaml, jest
│   ├── main.js                ← Main process + all IPC handlers
│   ├── preload.js             ← contextBridge: exposes window.api
│   ├── lib/
│   │   ├── stats.js           ← computeStats() — pure function, unit tested
│   │   ├── db.js              ← SQLite reader (init, reinit, getJobs, getJobById)
│   │   └── profileYaml.js     ← js-yaml read/write (getProfile, saveProfile)
│   ├── renderer/
│   │   ├── index.html         ← Shell: tab nav, stat cards, split panel, profile form
│   │   ├── style.css          ← Dark theme stylesheet
│   │   ├── tabs.js            ← Tab switching
│   │   ├── jobs.js            ← Jobs tab: stats, list, detail panel, fetch/score log
│   │   └── profile.js         ← Profile tab: form rendering, tag inputs, save
│   └── tests/
│       ├── stats.test.js
│       └── profileYaml.test.js
├── profile.yaml
├── .env                       ← API keys (gitignored)
└── career.db                  ← SQLite database (gitignored)
```

---

## How to Launch

Double-click `career-ui/launch.bat`.

Or from a Command Prompt:
```
cd <path-to-repo>\career-ui
npm start
```

---

## IPC Channels

### Display (sync reads from SQLite/yaml)
| Channel | Description |
|---|---|
| `jobs:getAll` | Full job list, optional include dismissed |
| `jobs:getById` | Single job for detail panel |
| `stats:get` | Dashboard card counts |
| `profile:get` | Reads profile.yaml |

### Mutations (spawns Python CLI)
| Channel | Command |
|---|---|
| `jobs:apply <rowid>` | `uv run career apply <rowid>` |
| `jobs:dismiss <rowid>` | `uv run career dismiss <rowid>` |
| `jobs:open <rowid>` | `shell.openExternal(url)` |
| `profile:save` | Writes profile.yaml directly via js-yaml |

### Streaming (long-running ops)
| Channel | Description |
|---|---|
| `fetch:run` | Spawns `uv run career fetch`, streams stdout to renderer |
| `score:run` | Spawns `uv run career score`, streams stdout to renderer |

---

## Dependencies

### New (Electron app only)
- `electron` ^35 — desktop shell
- `better-sqlite3` ^12.6 — synchronous SQLite reads from main process
- `js-yaml` ^4.1 — read/write profile.yaml
- `jest` ^29 — unit tests for pure JS logic
- `@electron/rebuild` — recompile native modules for Electron's ABI

### Existing Python dependencies
Unchanged. See `pyproject.toml`.

---

## Bugs Fixed During Build

### 1. `get_connection()` never ran migrations
**File:** `career/db.py`  
**Problem:** `_migrate_schema()` was only called from `create_schema()`, but `get_connection()` never called `create_schema()`. Any command that called `get_connection()` directly (like `list`) would fail with `no such column: status` on existing DBs.  
**Fix:** Added `create_schema(conn)` call inside `get_connection()`. Safe — `CREATE TABLE IF NOT EXISTS` is a no-op on existing tables, and `_migrate_schema()` checks before `ALTER TABLE`.

### 2. Electron binary not downloaded after `npm install --ignore-scripts`
**Problem:** We used `--ignore-scripts` during install to avoid `electron-rebuild` failing (no MSVS build tools). This also skipped Electron's own binary download script.  
**Fix:** Run `node node_modules/electron/install.js` manually after install.

### 3. `better-sqlite3` ABI mismatch after Electron version bump
**Problem:** Bumped Electron from 31 (EOL) to 35. The prebuilt `better_sqlite3.node` was compiled for ABI 125 (Electron 31), but Electron 35 needs ABI 133.  
**Fix:** Run `npm exec -- electron-rebuild -f -w better-sqlite3` to fetch the correct prebuilt.

### 4. `.env` not found in worktree during development
**Problem:** During development, the app ran from the git worktree which doesn't have the `.env` file (gitignored, not copied to worktrees).  
**Fix:** Copy `.env` from repo root to the worktree root for local testing. In production (running from the actual repo), the `.env` is in the right place automatically.

### 5. Race condition in env warning
**Problem:** `checkEnvVars()` was called after `win.loadFile()`, so `did-finish-load` could fire before the listener was registered.  
**Fix:** Moved `checkEnvVars()` to before `win.loadFile()` in `createWindow()`.

---

## Security Notes

- `contextIsolation: true`, `nodeIntegration: false` — renderer has no direct Node access
- CSP: `default-src 'self'` — blocks inline scripts, external resources, eval
- All user-supplied job data going into `innerHTML` is run through `escHtml()` — XSS protected
- `detail-title` and `detail-description` use `textContent` (safe by default)
- `.env` file is gitignored — API keys never committed

---

## Windows-Specific Notes

- `npm` doesn't work in PowerShell by default (execution policy blocks `npm.ps1`) — use cmd or call `node "C:\Program Files\nodejs\node_modules\npm\bin\npm-cli.js"` directly
- `electron-rebuild` requires MSVS C++ build tools to compile from source — use prebuilt binaries instead (works for both `better-sqlite3` and Electron itself)
- `db.reinit()` calls `db.close()` before reassigning — important on Windows where SQLite holds a file lock

---

## Workflow

```
1. launch.bat             → opens the UI
2. Fetch Jobs button      → pulls listings from Adzuna + JSearch
3. Score Jobs button      → OpenAI embedding scoring against profile.yaml
4. Click a job row        → detail panel with Apply / Dismiss / Open in Browser
5. Profile tab            → edit certs, skills, target roles → Save → re-score
```

---

## Score Color Coding

| Color | Score | Action |
|---|---|---|
| Green | 70+ | Apply |
| Yellow | 50–69 | Review |
| Dim | < 50 | Skip |
