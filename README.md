# Bharath's Career Radar

India AI / GenAI / LLM / RAG / FastAPI job dashboard, independent of ChatGPT subscriptions.

## What this does
- Displays the 26-job baseline exported 2026-12-15, including published job IDs, official apply URLs, suitability scores and skill gaps.
- Every day at **08:00 IST**, GitHub Actions polls configured public company job board feeds from Greenhouse, Lever and Ashby, plus India-oriented remote searches through Remotive and Himalayas; new relevant India jobs are appended and deduplicated.
- **Important:** the export is a historical snapshot, *not* proof that those roles are still open. New jobs are identified as listed by official ATS at last sync (not guaranteed live forever). Missing employer requisition IDs are displayed as "Not published".
- Progress and Saved changes are stored in your browser (localStorage) and are not synced across devices. Export a CSV to back them up.

## Setup
1. In the repo Settings > Pages > Build and deployment > Source, choose GitHub Actions.
2. In Settings > Actions > General > Workflow permissions, allow Read and write permissions so the collector can commit data/jobs.json.
3. In Actions, run Update AI jobs manually once to initialize data/jobs.json. Subsequent runs are scheduled for 02:30 UTC (08:00 IST). GitHub schedules can run late and may be paused after extended inactivity.
4. Visit https://tharunbharath05-dev.github.io/career-radar/ after the Deploy website run succeeds.

The automated search covers the configured company boards plus public remote-job feeds. It cannot guarantee every vacancy across LinkedIn, Naukri, MNCs, startups, and private company career sites. Remote roles may not accept applicants based in India; verify the employer listing. More verified company ATS boards can be added in data/boards.json. No paid API required. It neither applies to jobs nor claims jobs are individually revalidated beyond official board-feed presence. data/jobs.json is canonical once generated. Jobs are kept in history even if absent from later scans; this does not make them active.