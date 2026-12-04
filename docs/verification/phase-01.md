# Phase 01 verification

Date: **2026-12-02 (Asia/Jakarta)**. Workspace: `C:\Project\ecohome`.

**Final status: PASS — Phase 01 complete.** No Phase 02 or later behavior was implemented. No database, authentication, Docker, cloud deployment, local LLM, browser testing framework, broker configuration, or broker connection was added.

## Environment audit

| Item | Observed result | Status |
| --- | --- | --- |
| OS | Windows 11, build 26200; PowerShell | PASS |
| Workspace | Initially empty; no existing Git repository or project files | PASS |
| Node.js | 24.19.0 | PASS |
| npm | 11.17.0 via `npm.cmd` | PASS |
| Python | 3.14.5 x64 at `C:\Python314\python.exe`; project venv created | PASS |
| Git | 2.50.1.windows.1; initialized branch `main` | PASS |
| Initial disk free | 15,385,743,360 bytes (15.386 decimal GB) | PASS |
| Version compatibility | Registry engine metadata accepts Node 24; pip binary-only dry run resolved every requested package for Python 3.14 / Windows x64 before installation | PASS |

The registered Microsoft Store Python 3.11 executable returned access denied, so it was not used. PowerShell blocked `npm.ps1`; `npm.cmd` worked without changing execution policy. The first restricted network checks could not reach registries; reviewed network-enabled commands completed them. A frontend install hit ECONNRESET; a cache-assisted retry with limited concurrency succeeded. The initial ESLint 9 deprecation was resolved by selecting compatible ESLint 10 packages before validation.

The sandbox process launcher later failed with `helper_unknown_error: setup refresh had errors`. Remaining local verification used reviewed commands outside that failing launcher. Git detected the sandbox account as the repository owner; the command-scoped `-c safe.directory=C:/Project/ecohome` override worked. No global Git configuration was changed.

## Installed versions

| Frontend | Version |
| --- | --- |
| React / React DOM | 19.3.1 |
| Vite / React plugin | 8.4.1 / 6.3.1 |
| TypeScript | 5.9.3 |
| Tailwind CSS / Vite plugin | 4.3.5 |
| Lucide React | 1.86.0 |
| Recharts | 3.11.3 |
| ESLint / typescript-eslint | 10.16.0 / 8.74.0 |

| Backend | Version |
| --- | --- |
| FastAPI | 0.165.0 |
| Uvicorn | 0.55.0 |
| Paho MQTT | 2.2.0 |
| NumPy | 2.5.5 |
| Pandas | 3.1.2 |
| Scikit-learn | 1.9.1 |
| Joblib | 1.6.0 |
| Pytest | 9.2.0 |
| HTTPX | 0.29.0 |

Exact dependency trees are retained in `frontend/package-lock.json` and `backend/requirements-lock.txt`. Python installation used `--only-binary=:all: --no-cache-dir`. npm reported zero vulnerabilities on the successful install. Its project-local download cache was removed after installation; installed packages remain available.

## Executed verification

Commands are relative to the indicated directory. Each PASS below has an observed successful result.

| Check | Command / method | Result |
| --- | --- | --- |
| Frontend dependencies | `npm.cmd ls --depth=0` in frontend | PASS; all declared packages present, exit 0 |
| TypeScript | `npm.cmd run typecheck` in frontend | PASS; `tsc -b`, exit 0 |
| Production build | `npm.cmd run build` in frontend | PASS; Vite built index HTML, CSS and JS, exit 0 |
| Lint | `npm.cmd run lint` in frontend | PASS; ESLint exit 0 |
| Backend dependencies | `.\.venv\Scripts\python.exe -m pip check` in backend | PASS; no broken requirements |
| Backend native imports | Import FastAPI, Uvicorn, Paho MQTT, NumPy, Pandas, sklearn, Joblib, Pytest, HTTPX | PASS; all imports succeeded |
| Backend tests | `.\.venv\Scripts\python.exe -m pytest` in backend | PASS; 6 passed in 1.56 seconds, one dependency warning |
| Frontend live HTTP | `npm.cmd run dev`, then Python urllib GET `http://localhost:5173/` | PASS; HTTP 200, EcoHome title and React entry module |
| Vite module/CSS serving | urllib GET `/src/App.tsx` and `/src/index.css` | PASS; HTTP 200, expected placeholder text and generated Tailwind class |
| Backend live HTTP | Uvicorn with `--host localhost --port 8000`; urllib GET `/api/health` | PASS; HTTP 200 and expected JSON |
| Local CORS | GET health with Origin `http://localhost:5173` | PASS; matching Access-Control-Allow-Origin |
| External CORS | OPTIONS health from `https://example.com` | PASS; HTTP 400, no Access-Control-Allow-Origin |
| Localhost binding | `Get-NetTCPConnection -State Listen` filtered to 5173/8000 | PASS; Vite `::1:5173`; Uvicorn `::1:8000` and `127.0.0.1:8000`; no wildcard listeners |
| Git status | `git -c safe.directory=C:/Project/ecohome status --short --branch` | PASS; new files only, main, no commits yet |
| Git ignores | `git ... check-ignore frontend/node_modules frontend/dist backend/.venv backend/.pytest_cache` | PASS; all four excluded |
| Git remotes | `git -c safe.directory=C:/Project/ecohome remote -v` | PASS; none configured |
| Project storage / disk free | `python scripts/measure-storage.py` | PASS; below 1.5 GB including dependencies/builds/Git |

Live health response:

```json
{"status":"ok","service":"ecohome-api","version":"0.1.0","mqtt":"disabled"}
```

Tests cover the health contract, allowed local CORS preflight, rejected external preflight, and three non-local/wildcard configuration cases. Starlette emitted a deprecation warning about its TestClient HTTPX adapter recommending `httpx2`; all tests passed with the requested HTTPX package. No extra HTTP client was installed merely to remove the warning.

Build output: HTML 0.49 kB, CSS 8.72 kB (2.67 kB gzip), JS 225.17 kB (71.01 kB gzip). The chart package is installed for future work but not imported into the placeholder.

## Storage snapshot

- Actual file content bytes: **561785037** (approximately 0.562 decimal GB).
- Conservative file storage rounded to 4096-byte Windows clusters: **643452928** bytes (approximately 0.644 decimal GB).
- Budget: **1,500,000,000 bytes**; both measurements PASS with substantial headroom.
- Remaining C: space: **14637047808** bytes (approximately 14.64 decimal GB).
- Includes frontend node_modules, Vite cache, dist, backend venv and test caches, source, documentation, and Git. No directories are excluded by the measurement.
- File storage estimation excludes directory/MFT metadata; free space is measured directly from the volume. Free space can change with other system activity.

## Files and scope

Created root `README.md`, `AGENTS.md`, `.gitignore`, `.env.example`; frontend manifests/lock/configs/entrypoint/placeholder/styles; backend modular application, health schema/route, CORS configuration, tests, requirements and lock; launch and storage helper scripts; this report. Empty Git-retained directories exist for firmware, runtime/synthetic data, models, and training.

Only health API and setup behavior are implemented. Future responsibilities and an eight-phase, 120-minute target roadmap are documented in README. Generated dependencies/builds/data are ignored. No commit, remote, or deployment was created. Temporary verification servers are stopped after the live checks; use the README commands to start the application.

## Limits and blockers

No blocking issue remains for Phase 01. Browser rendering, visual appearance, and user interaction were **not browser-tested**; HTTP serving, transformed frontend modules, type checking, build and lint were verified. No browser automation dependency was installed. MQTT, device simulation, persistence operations, and ML behavior were intentionally not tested or implemented.

References used for compatibility/setup: [Vite](https://vite.dev/guide/), [Tailwind Vite integration](https://tailwindcss.com/docs/installation/using-vite), [Scikit-learn](https://scikit-learn.org/stable/install.html), plus current npm engine metadata and pip binary-only resolution.
