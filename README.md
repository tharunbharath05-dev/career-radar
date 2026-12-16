# Career Radar

[Open Career Radar](https://tharunbharath05-dev.github.io/career-radar/) · [Portal alerts](https://tharunbharath05-dev.github.io/career-radar/#alerts)

All matches covers AI or Python roles in Bengaluru, Chennai, Hyderabad, Coimbatore and remote roles available in India. All experience levels can appear. The score estimates keyword overlap. Always check eligibility and whether the opening is still active. Full history retains older jobs, including roles outside these filters. Progress stays in the browser. Export CSV to keep a backup.

## Company Scout

Enter a company name to see all roles on supported official boards. The search prioritizes preferred roles without filtering by experience. It checks Greenhouse, mapped Ashby and Lever boards, and matching SmartRecruiters companies. For known boards a dated snapshot is available when live requests fail. Other employers may have only previously verified links. Experience text is extracted from the posting and may include preferred or alternative qualifications.

## Two-hour updates

* GitHub Actions schedules the collector every two hours at minute 30 UTC (even hours in India). It reads the boards in data/boards.json, including Himalayas, Jobicy and Remotive. It updates data/collector-jobs.json and deploys Pages. The scheduler can run late.
* A separate two-hour task checks available public results and job alerts from the 18 sources in data/portals.json. It writes public vacancy facts to data/verified-jobs.json. This step depends on task and connector availability. The public website has no access to accounts. A source count measures matching listings in the dashboard, regardless of age. It does not guarantee a subscription or a complete scan.
* The jobs array holds employer-verified records. The portal_jobs array holds unverified portal records with portal, company, title, location, experience, apply_url, first_seen and last_seen. Use clean, direct HTTPS vacancy URLs only. The portal_scan field is the latest scan date in India. Check for personal details and redirects before committing. The repository itself is public.
* scripts/package_pages.py merges these records with data/jobs.json (legacy history), preserves existing tracker keys and writes the public site under _site. Portal listings can also appear under employer listings when the same job has an official posting. Dates measure discovery, not publication by an employer.

Run python3 scripts/test_radar.py and python3 scripts/package_pages.py before deploying. Pages uses GitHub Actions and the collector requires repository contents write access.
