# Shortlist · Task 03 recruiter dashboard

![Review queue](evidence/dashboard.png)

## Try it
Open index.html directly in a modern browser for an offline simulation. It uses an embedded snapshot of the supplied JSON. Changes reset on reload. The same mode runs on github.io. For the integrated version, open this folder in VS Code and run with Python 3.12 in a virtual environment.

```sh
python -m pip install -r requirements.txt
python api.py
```

Visit http://127.0.0.1:8000 and use Ctrl+C to stop. Use this URL instead of Live Server. Select Open and choose APPLICATION-0011. Start review, then switch to Pending and search 0011. Finish review and confirm closure. Look under Closed to verify. Select APPLICATION-0015 to inspect a read-only assignment. Clear resets search, assignment and status filters. Counts show the entire dataset. When a row leaves the filter, the panel selects the first visible match.

## Data flow and assumptions
The original synthetic files are under input/ with download suffixes removed. working.csv is an unchanged copy of practice-data.csv. Startup compares bytes, checks dictionary fields and matches all 24 records with mock-input.json. The inherited Task 02 FastAPI service and SQLite schema seed local.sqlite once with 9 open, 10 pending and 5 closed applications. Subsequent runs keep updates. Stop the server and move local.sqlite to a backup to restart from the original snapshot.

GET /applications supplies the queue. JavaScript filters the snapshot locally by status, assignment and partial ID. Refresh retrieves current data. PATCH /applications/{application_id}/status sends the expected status and recruiter action target. The database records accepted changes in history. Stale updates require refresh.

- application_id is a unique text key, preserving zeros.
- role is a fictional owner, agent or requester category.
- status progresses from open through pending to closed. Closed has no outgoing action.
- submitted_date is specified as ISO date/time. All supplied values are placeholders preserved verbatim. No calendar dates are inferred. New API submissions require ISO dates.
- reviewer_role assigns recruiter or viewer. Only recruiter assignments permit review actions. The API retains candidate withdrawal from Task 02.

The dashboard assumes the recruiter role. No real authentication or ownership verification is provided. Use only synthetic data in a sandbox. The static demo has no backend enforcement or persistent storage.

## Repeat validation
With dependencies installed, run the following from the project root with port 8173 available.

```sh
python -m pip install playwright
python -m playwright install chromium
python verify.py
```

The suite starts an isolated server and temporary SQLite database, runs desktop and mobile Chromium checks, tests an emulated static origin, and regenerates evidence/validation.csv using the supplied template. T01 starts a review, T02 submits an empty body and T03 attempts an unauthorized update. See evidence/checks.log for results and evidence/ for screenshots. No changes are made to the working database.
