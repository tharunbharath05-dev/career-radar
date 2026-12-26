# Career Radar — India
[Open Career Radar](https://tharunbharath05-dev.github.io/career-radar/) · [Run manual GitHub workflow](https://github.com/tharunbharath05-dev/career-radar/actions/workflows/update.yml)

## Use the manual search
- **Public Pages:** click Search jobs. It reloads published job snapshots, tries the public Freehire API in the browser (subject to CORS), and opens GitHub Actions. In GitHub, choose **Run workflow** on main. Once its pipeline deploys, refresh the dashboard. A public static site cannot securely dispatch an authenticated GitHub workflow without credentials.
- **Private localhost (one-click full search):** install Node.js 24+ and Python 3.12+, clone this repository and double-click `Start_Career_Radar.cmd` on Windows, or run `python scripts/local_radar.py`. The server binds to 127.0.0.1:8765 only. Click Search jobs to run the same collector immediately. No Claude, Bun, paid API, or LaTeX dependency for discovery.
- No scheduled collection. No AI tokens for the connector collector, filtering, deduplication, tracking or form/address extraction. GitHub Actions usage is subject to account limits.
- Search is bounded: 4 role queries per portal, up to 20 results each, stops after source failure; source availability and limits are reported. Unknown experience and work mode are visible with explicit verification warnings. 0–3 year minimum accepted; 2–3 year minimum labeled stretch; senior roles and remote postings excluded. Older records remain in archive.

## Sources
Actual MIT-licensed search adapters from [AI Job Search India](https://github.com/ashutoshgh/ai-job-search-india): Instahyre, Cutshort, Hirist, ProtocolJobs, Freehire, Randstad India, IIMJobs. Includes selected pre-existing public Greenhouse, Lever and Ashby employer boards. Other portal links and source coverage are provided, but no claim of complete or guaranteed live access. LinkedIn and Indeed automated access is restricted; use their native search or alerts. Foundit search is blocked; open listings manually. No bypasses or remote-only feeds. See vendor attribution.

## Workspace
- Discover: filter, score by keywords, preserve source links, save and track jobs, manually add public vacancies.
- Hiring posts: open LinkedIn native search, paste a public post and extract explicit CV-email instructions and potential form URLs. Verify recipient/link and work mode; Gmail compose opens a draft only, does not send or attach. No automated access to personal LinkedIn session or complete posts coverage.
- Applications: preserve existing local tracker key, status and saved jobs, import prior CSV or JSON backups, export private JSON backup. Profile and pasting CV/application data is browser-local, never uploaded to GitHub.
- Prepare application: choose a job, paste full job description if necessary, copy the specific prompt into ChatGPT. On-demand instructions include tailored CV, cover letter, review/revision, editable DOCX/PDF and ATS text extraction, interview preparation, follow-up, skill-gap analysis, public profile expansion, Gmail status review and application reporting. These are **ChatGPT handoffs**, not an embedded Claude/OpenAI API. Review all AI outputs before submission. Never send email or apply automatically. Template instructions are saved locally. For Gmail sync, ChatGPT's connected Gmail can propose status updates; update the tracker manually. No claims of full Gmail automation.

## Privacy
The repository and Pages are public. Only public vacancy facts go into the published data. Never commit CVs, personal emails, attachments, browser backups or job-alert email bodies. The local server accepts same-origin search POSTs only, serves only the packaged _site, and does not provide arbitrary URL fetching or command execution. Use a trusted personal browser and keep exported backups private.

## Validation
```sh
python -m unittest discover -s scripts -p test_india.py
node scripts/test_workspace.cjs
python scripts/package_pages.py
```
The original historical data and tracker keys are retained. Source APIs change; a successful offline test is not evidence of live source access.
