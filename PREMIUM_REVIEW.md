# FoodGuard AI v3.1 Premium review build

**Review only.** Stable v3.0 remains in C:\major project\FoodGuard2. No deployment, credential reset, remote push, package installation or changes to backend source or existing tests. The project folder had no .git directory. All files including local changes were copied. Keep these folders private.

## Run locally from PowerShell

For stable only, use the original commands in a fresh terminal.

    Set-Location 'C:\major project\FoodGuard2'
    .\start.bat
    # Use .\stop.bat here to stop stable.

For Premium, run the installed Ollama service if offline. In a separate terminal use the following command only if Ollama is stopped.

    & "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" serve

Then launch Premium from a fresh terminal.

    Set-Location 'C:\major project\FoodGuard31'
    .\.venv\Scripts\python.exe premium.py

Open http://127.0.0.1:5310 and initialize a separate review administrator under Admin Portal on first use. Register a demo consumer. Ctrl+C stops the preview. Its local database and uploads persist under premium-local. A separate cookie and per-launch secret require a fresh login after restart. The verified copy of the original database and uploads is retained separately. Preview intentionally starts empty. Avoid the copied legacy batch scripts and Vite dev server in Premium because they target the original port. The launcher's app factory, homepage and session endpoint passed a test-client check.

## Backup and rollback

Backup C:\major project\FoodGuard-backup-20261222-183734 contains stable (full tree) and snapshot.db (SQLite online backup). SHA-256 file manifests matched for all 22,273 files in source, backup and restored copy before isolating runtime data. SQLite integrity_check returned ok on the snapshot and restored database. Stable database file hash matched the backup again after tests. SQLite opened read-only for backup and created WAL/SHM sidecars. No stable application or migration was run.

For routine rollback stop Premium and start the unchanged stable folder. For disaster recovery stop both applications and keep any current data separately. Restore into a new, unused path. These commands preserve the original folder and use the byte-for-byte tree, including the matching SQLite files.

    $backup = 'C:\major project\FoodGuard-backup-20261222-183734'
    $restore = 'C:\major project\FoodGuard30-recovered'
    if (Test-Path $restore) { throw 'Use a new destination' }
    Copy-Item -LiteralPath "$backup\stable" -Destination $restore -Recurse -Force -ErrorAction Stop
    Set-Location $restore
    .\.venv\Scripts\python.exe -c "import sqlite3; c=sqlite3.connect('file:foodguard.db?mode=ro', uri=True); assert c.execute('pragma integrity_check').fetchone()==('ok',); print('ok')"

For independent recovery of the logical database, use snapshot.db in a separate clean recovery tree without stale WAL or SHM files. Keep matching uploads and secret.key together. Review records before starting any recovered server. Do not copy test data into stable.

## Changes and evidence

All 30 modules retain their existing routes. Shared styles update form controls, typography, focus, cards, navigation and light/dark surfaces. The landing page adds report and workflow actions, an illustrated evidence sequence and authenticated dashboard access. Consumer tracking now separates current and completed stages, shows skipped system review, updates list status from case detail and guards stale responses. Acceptance requiring manual closure remains pending. The admin dashboard refreshes live information every 30 seconds while visible, keeps draft policies during background refresh and wraps KPI labels. Shorter transitions respect reduced motion. Mobile uses the home icon where the wordmark previously clipped.

Changed files under frontend/src include App.jsx, index.css, components/PageHeader.jsx, components/PageTransition.jsx, layouts/PortalLayout.jsx, i18n/translations.js, pages/LandingPage.jsx, pages/admin/AdminDashboard.jsx, pages/consumer/ConsumerDashboard.jsx, pages/consumer/TrackComplaint.jsx and new pages/consumer/stageState.mjs. Also added premium.py, review_browser.py, review_landing.py, check_timeline.mjs, this report, local ignore rules and rebuilt frontend/dist. Review logs and screenshots are in review. Test databases and uploads are in isolated-* and qa.db. The copied PID and secret were archived locally and excluded from Git.

## Final browser verification

Open review/index.html for 20 linked screenshots. The initial reload run (review/final.log) exposed a route reset during session loading. App.jsx now waits for session readiness before changing the URL. The subsequent run (review/verified.log) passed desktop and mobile navigation for 15 modules per role, authenticated home without duplicate login, resolution acceptance, resolved state after reload, PDF and logout. All 30 phone routes measured zero horizontal overflow in main at 390px with the test accounts, mostly empty states. The local preview passed FAQ and anchor checks, theme persistence and 45 width/language/tab combinations in a reduced-motion browser context (review/landing.log). The last frontend-only fix was built and tested in Edge after backend regression.

To repeat the main checks in a fresh PowerShell from FoodGuard31 with Ollama running, stop the preview before review_landing.py. Browser checks use 5392 or 5393 with fresh isolated data. Use only on this development copy.

    $env:PYTHONUTF8='1'
    $env:FOODGUARD_DB_PATH='qa.db'
    $env:FOODGUARD_UPLOAD_DIR='qa-uploads'
    $env:FOODGUARD_PORT='5391'
    $env:FOODGUARD_SECRET_KEY=[guid]::NewGuid().ToString('N')
    npm.cmd --prefix frontend run build
    .\.venv\Scripts\python.exe -c "from backend.app import create_app; create_app(start_worker=False)"
    .\.venv\Scripts\python.exe -m pytest backend/tests -q -rs
    node check_timeline.mjs
    .\.venv\Scripts\python.exe review_browser.py rerun
    .\.venv\Scripts\python.exe review_landing.py

## Results

- First isolated backend attempt had 53 passes, 3 offline skips and a PDF failure from an uninitialized schema. After initializing qa.db and starting local Ollama, unchanged baseline passed 57/57 in 137.19 seconds. Regression passed 57/57 in 116.09 seconds including live qwen2.5:1.5b. Some unit tests use their original fixtures and mocks.
- Baseline and Premium production builds passed. See review/phase1.log through phase9.log. Each phase received a build check. Browser coverage was accumulated across runs. Eight stage-state assertions passed with node check_timeline.mjs.
- Playwright Edge used fresh databases, real backend and sample evidence. Baseline smoke covered registration, administrator initialization, immediate login/logout, three language selections, themes and both sets of 15 desktop routes. See review/before.log and review/before.
- Premium exercised policy save, pause/resume, collapse/expand, keyboard resize, label plus invoice upload, automatic proposal, acceptance, skipped human review and PDF signature. Separate evidence and reject runs covered a missing-evidence request, upload, replacement, withdrawal and referral after rejection. Screenshots and logs are in review/after, review/evidence and review/reject and adjacent .log files.
- The unchanged legacy browser test timed out on the former Administrator Dashboard text at baseline. Premium reached its manual approval step, which conflicts with default automatic activation. See legacy-before.log and legacy-after.log. No assertions were removed or rewritten. Independent runs follow the actual registration response.
- Strict acceptance remains open. Navigation smoke checks do not certify every action, role permission, dropdown, validation path, chart, recording, technical panel or policy combination. The replacement run verified a successful request and UI refresh without waiting for a second complete investigation before withdrawal. PDF downloads were checked for a PDF signature, not pixel-level fidelity. Language switching does not mean every label is translated. No production data was used in browser checks.

