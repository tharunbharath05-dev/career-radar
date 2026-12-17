# Career Radar

[Open Career Radar](https://tharunbharath05-dev.github.io/career-radar/) · [Portal alerts](https://tharunbharath05-dev.github.io/career-radar/#alerts)

Verified matches covers recent employer-verified AI, data science and Python roles in Bengaluru, Chennai, Hyderabad, Coimbatore and remote roles available in India. Candidates with 0–2 years of experience can qualify; ranges starting at 1 or 2 years may also appear. Senior roles and unclear experience are excluded from the default view. The score estimates keyword overlap. Always check eligibility and whether the opening is still active. Full history retains older jobs, including roles outside these filters. Progress stays in the browser. Export CSV to keep a backup.

## Company Scout

Enter a company name to see AI and Python roles for the four selected cities and remote India, across all experience levels. The same title, skill and location checks apply to all Company Scout results. The Accenture India index is enriched in batches. Wipro, Capgemini, EY and Deloitte use public career indexes. Other companies may have no accessible official feed. It checks Greenhouse, mapped Ashby and Lever boards, and matching SmartRecruiters companies. For known boards a dated snapshot is available when live requests fail. Other employers may have only previously verified links. Experience text is extracted from the posting and may include preferred or alternative qualifications.

## On-demand updates

* Search jobs starts a browser scan of public job feeds and reads the latest published snapshots and portal records. Local results are stored separately from tracking preferences. Source status distinguishes live, published, and unavailable data. The browser does not have access to private mail.
* The shared collector runs only through the signed-in GitHub Actions **Update AI jobs** workflow using **Run workflow** on main. It reads the boards in data/boards.json, including Himalayas, Jobicy and Remotive. It updates data/collector-jobs.json and deploys Pages.
* The daily private task checks OpeningsFirst, Firecrawl and the 10 official ATS platforms (Greenhouse, Lever, Ashby, Workday, Workable, SmartRecruiters, iCIMS, Jobvite, Recruitee and JazzHR), plus available public results and job alerts from the 18 sources in data/portals.json. It writes public vacancy facts to data/verified-jobs.json. This step depends on task and connector availability. The public website has no access to accounts. A source count measures matching listings in the dashboard, regardless of age. It does not guarantee a subscription or a complete scan.
* The jobs array holds employer-verified records, including public summaries and posting dates where known. The closed_jobs array records confirmed closures without deleting history. The ats_scan and ats_coverage fields record daily source-specific coverage. The portal_jobs array holds unverified portal records with portal, company, title, location, experience, apply_url, first_seen and last_seen. Use clean, direct HTTPS vacancy URLs only. The portal_scan field is the latest scan date in India. Check for personal details and redirects before committing. The repository itself is public.
* scripts/package_pages.py merges these records with data/jobs.json (legacy history), preserves existing tracker keys and writes the public site under _site. Portal listings can also appear under employer listings when the same job has an official posting. Dates measure discovery, not publication by an employer.

Run python3 scripts/test_radar.py and python3 scripts/package_pages.py before deploying. Pages uses GitHub Actions and the collector requires repository contents write access.
