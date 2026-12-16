"""Build GitHub Pages with public job information and the existing dashboard assets."""

import hashlib
import json
import shutil
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from update_jobs import fit_score

ROOT = Path(__file__).resolve().parents[1]
QUERY_FIELDS = {
    "gh_jid", "in_iframe", "jid", "jobid", "job_id", "jobseqno",
    "jrid", "mode", "pid", "rrid", "stid", "tenantid",
}
ORIGINS = {"CSV baseline", "Official ATS feed", "Himalayas feed", "Jobicy feed", "Remotive feed"}


def read_feed(path):
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def public_url(value):
    parts = urlsplit(value or "")
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return ""
    query = urlencode([
        (key, val) for key, val in parse_qsl(parts.query)
        if key.casefold() in QUERY_FIELDS and val and all(
            char.isascii() and (char.isalnum() or char in "-_.") for char in val
        )
    ])
    return urlunsplit(("https", parts.netloc, parts.path, query, ""))


def posting_keys(job):
    company = " ".join(job["company"].casefold().split())
    job_id = job["job_id"].casefold()
    if job_id and job_id != "not published":
        yield ("id", company, job_id)
    link = urlsplit(job["apply_url"])
    job_query = tuple(sorted(
        (key.casefold(), val) for key, val in parse_qsl(link.query)
        if key.casefold() not in {"mode", "in_iframe"}
    ))
    path = link.path.rstrip("/")
    if link.hostname and (job_query or path not in {"", "/careers", "/jobs"}):
        yield ("url", link.hostname.removeprefix("www."), path, job_query)
    title = " ".join(job["title"].casefold().split())
    location = " ".join(job["location"].casefold().split())
    yield ("role", company, title, location)


def public_job(job, *, verified=False):
    url = public_url(job.get("apply_url"))
    origin = "Verified employer listing" if verified else job.get("origin")
    if not verified and origin not in ORIGINS:
        origin = "Official ATS feed"
    if verified and (not url or not job.get("company") or not job.get("title")):
        raise ValueError("A verified listing is missing an employer, title, or HTTPS URL")

    # The legacy shortlist can contain private assessments. Use public job fields
    # for display and recompute the score using the same keyword rubric as the collector.
    summary = "" if verified or origin == "CSV baseline" else (job.get("summary") or "")
    score = fit_score(job["title"], summary)
    key = job.get("key")
    if verified:
        identity = f"{job['company']}\n{job.get('job_id')}\n{url}"
        key = "verified:" + hashlib.sha256(identity.encode()).hexdigest()[:20]
    return {
        "key": key,
        "title": job["title"],
        "company": job["company"],
        "job_id": "Not published" if origin == "Remotive feed" else (job.get("job_id") or "Not published"),
        "location": job.get("location") or "",
        "experience": job.get("experience") or "",
        "apply_url": url,
        "source_url": public_url(job.get("source_url")) or url,
        "summary": summary,
        "first_seen": job.get("first_seen") or "",
        "last_seen": job.get("verified_on" if verified else "last_seen") or job.get("first_seen") or "",
        "origin": origin,
        "fit": score,
        "category": "Apply First" if score >= 85 else "Good Match" if score >= 70 else "Stretch",
        "role_focus": "AI / Python Engineering",
    }


def merge_jobs(legacy, collector, verified):
    by_key = {}
    for feed in (legacy, collector):
        by_key.update((job["key"], public_job(job)) for job in feed.get("jobs", []))
    by_posting = {
        posting: key for key, job in by_key.items() for posting in posting_keys(job)
    }
    for row in verified.get("jobs", []):
        job = public_job(row, verified=True)
        postings = list(posting_keys(job))
        for posting in postings:
            if posting in by_posting:
                prior = by_key[by_posting[posting]]
                if posting[0] == "role" and prior["job_id"] != job["job_id"] and "Not published" not in (prior["job_id"], job["job_id"]):
                    continue
                job["key"] = prior["key"]
                dates = [value for value in (job["first_seen"], prior["first_seen"]) if value]
                job["first_seen"] = min(dates, default="")
                break
        by_key[job["key"]] = job
        by_posting.update((posting, job["key"]) for posting in postings)
    return list(by_key.values())


def main():
    legacy = read_feed(ROOT / "data/jobs.json")
    collector = read_feed(ROOT / "data/collector-jobs.json")
    verified = read_feed(ROOT / "data/verified-jobs.json")
    scan = collector or legacy
    metadata = {
        name: scan[name]
        for name in ("updated_at", "sources_ok", "sources_total", "scanned_posts", "new_jobs")
        if name in scan
    }
    metadata["sources_failed"] = [source.partition(":")[0] for source in scan.get("sources_failed", [])]
    metadata["jobs"] = merge_jobs(legacy, collector, verified)
    output = ROOT / "_site"
    (output / "data").mkdir(parents=True, exist_ok=True)
    for asset in ("index.html", "app.js", "style.css"):
        shutil.copyfile(ROOT / asset, output / asset)
    (output / "data/jobs.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Packaged {len(metadata['jobs'])} public job listings")


if __name__ == "__main__":
    main()
