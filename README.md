# career-agent

A personal job search tool that fetches listings from Adzuna and JSearch, scores them against your profile using OpenAI embeddings, and surfaces the best matches through a desktop UI or CLI.

![Python](https://img.shields.io/badge/Python-3.11+-blue) ![Electron](https://img.shields.io/badge/Electron-35-47848F) ![SQLite](https://img.shields.io/badge/SQLite-local-green)

---

## What it does

- Pulls job listings from **Adzuna** and **JSearch (RapidAPI)** for every role in your profile
- Embeds each listing and your profile using **OpenAI text-embedding-3-small**
- Scores jobs on a 0–100 scale combining semantic similarity, cert matches, title relevance, location preference, and salary floor
- Stores everything locally in **SQLite** — no cloud, no account required
- Desktop UI lets you review, apply, and dismiss jobs without touching the CLI

---

## Stack

| Layer | Tech |
|---|---|
| CLI | Python, Typer, Rich |
| Fetch | httpx → Adzuna API, JSearch RapidAPI |
| Scoring | OpenAI embeddings + rule-based scoring |
| Storage | SQLite via `better-sqlite3` (UI) and Python `sqlite3` (CLI) |
| Desktop UI | Electron 35, vanilla JS, contextBridge IPC |
| Config | `profile.yaml` — your skills, certs, target roles, salary floor |

---

## Setup

### Prerequisites

- Python 3.11+
- [uv](https://github.com/astral-sh/uv) — Python package manager
- Node.js 18+
- API keys for [Adzuna](https://developer.adzuna.com/), [JSearch (RapidAPI)](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch), and [OpenAI](https://platform.openai.com/)

### 1. Clone and install Python deps

```bash
git clone https://github.com/<your-username>/career-agent.git
cd career-agent
uv sync
```

### 2. Configure API keys

```bash
cp .env.example .env
```

Edit `.env` and fill in your keys:

```
OPENAI_API_KEY=sk-...
ADZUNA_APP_ID=...
ADZUNA_APP_KEY=...
JSEARCH_API_KEY=...
```

### 3. Set up your profile

Edit `profile.yaml` with your own skills, certifications, target roles, and salary floor. This is what the scoring engine runs against.

### 4. Install Electron UI deps

```cmd
cd career-ui
node "C:\Program Files\nodejs\node_modules\npm\bin\npm-cli.js" install --ignore-scripts
node node_modules/electron/install.js
npm exec -- electron-rebuild -f -w better-sqlite3
```

> **Note:** The `--ignore-scripts` flag skips `electron-rebuild` during install to avoid needing MSVS C++ build tools. The last command fetches the correct prebuilt binary for your Electron version.

---

## Usage

### Desktop UI

Double-click `career-ui/launch.bat` to open the app.

**Workflow:**
1. Click **Fetch Jobs** — pulls listings for all your target roles
2. Click **Score Jobs** — embeds and scores everything against your profile
3. Click a job row — opens the detail panel with Apply / Dismiss / Open in Browser
4. **Profile tab** — edit your certs, skills, and target roles, then Save and re-score

### CLI

Run commands from the repo root:

```bash
# Fetch new listings
uv run career fetch

# Score all listings
uv run career score

# List top jobs
uv run career list

# Show full details for job #12
uv run career show 12

# Mark as applied
uv run career apply 12

# Dismiss
uv run career dismiss 12

# Open in browser
uv run career open 12
```

---

## Score breakdown

| Range | Label | Meaning |
|---|---|---|
| 70–100 | High | Apply |
| 50–69 | Medium | Review |
| 0–49 | Low | Skip |

Scores combine:
- **Semantic (0–60):** cosine similarity between your profile embedding and the job description
- **Cert match (0–15):** how many of your certs appear in the job description
- **Title match (0–10):** job title overlaps with your target roles
- **Location (0–10):** remote preference vs. job's remote field
- **Salary (0–5):** job's listed min salary meets your floor

---

## Project structure

```
career-agent/
├── career/               # Python package
│   ├── cli.py            # Typer CLI commands
│   ├── db.py             # SQLite helpers
│   ├── fetch.py          # Adzuna + JSearch fetch and normalize
│   ├── profile.py        # Profile load, validate, embed
│   └── score.py          # Scoring functions
├── career-ui/            # Electron desktop app
│   ├── main.js           # Main process + IPC handlers
│   ├── preload.js        # contextBridge API surface
│   ├── launch.bat        # Double-click launcher (Windows)
│   ├── lib/              # db.js, stats.js, profileYaml.js
│   └── renderer/         # index.html, jobs.js, profile.js, style.css
├── tests/                # Python tests (pytest)
├── profile.yaml          # Your profile — gitignored
├── .env                  # API keys — gitignored
└── career.db             # SQLite database — gitignored
```

---

## Running tests

```bash
# Python tests
uv run pytest

# JS unit tests
cd career-ui
npm test
```
