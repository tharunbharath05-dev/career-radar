"""Build GitHub Pages with public job information and the existing dashboard assets."""

import hashlib
import json
import shutil
import re
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from update_jobs import fit_score, eligible, locations, feed_origin

ROOT = Path(__file__).resolve().parents[1]
QUERY_FIELDS = {
    "jk", "jl", "gh_jid", "in_iframe", "jid", "jobid", "job_id", "jobseqno",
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


PORTALS = read_feed(ROOT / "data/portals.json")


def portal_job(row):
    name = row["portal"]
    url = public_url(row["apply_url"])
    link = urlsplit(url)
    host = (link.hostname or "").removeprefix("www.").removeprefix("in.")
    if host not in PORTALS.get(name, []) or link.netloc != link.hostname:
        raise ValueError("Expected a direct portal host")
    if url != row["apply_url"] or re.search(
        r"(?i)(?:%40|@|/(?:track|click|redirect|unsubscribe|email|login|alerts?)(?:/|$))", url
    ) or link.path.rstrip("/") in {"", "/jobs", "/jobs/search", "/search"}:
        raise ValueError("Expected a clean public job permalink")
    if name == "Indeed":
        if link.path != "/viewjob" or not re.fullmatch(r"jk=[0-9a-f]{16}",link.query):
            raise ValueError("Expected a public Indeed job key")
    elif name == "LinkedIn":
        if not re.fullmatch(r"/jobs/view/(?:[\w-]+-)?\d+/?", link.path) or link.query:
            raise ValueError("Expected a LinkedIn job ID")
    elif name == "Naukri":
        if not re.fullmatch(r"/(?:jd/)?job-listings-[\w-]+-\d+/?", link.path) or link.query:
            raise ValueError("Expected a Naukri listing")
    elif link.query and not re.fullmatch(r"(jl|jid|jobid|job_id)=[\w-]+", link.query, re.I):
        raise ValueError("Unexpected portal query")
    if not row["company"].strip() or not eligible(row["title"], row["location"], ""):
        raise ValueError("Missing employer or out-of-scope portal listing")
    for field in ("first_seen", "last_seen"):
        date.fromisoformat(row[field])
    job = public_job({k: row.get(k,"") for k in (
        "title","location","company","experience","apply_url","first_seen","last_seen"
    )})
    job.update(key="portal:"+hashlib.sha256(url.encode()).hexdigest()[:20],
               origin=name+" alert", portals=[name], alert=True)
    return job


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
    location = tuple(locations(job["location"])) or job["location"].casefold()
    yield ("role", company, title, location)


def ats_name(url):
    host = (urlsplit(url).hostname or "").lower()
    domains = {
        "greenhouse.io": "Greenhouse", "lever.co": "Lever", "ashbyhq.com": "Ashby",
        "myworkdayjobs.com": "Workday", "workable.com": "Workable",
        "smartrecruiters.com": "SmartRecruiters", "icims.com": "iCIMS",
        "jobvite.com": "Jobvite", "recruitee.com": "Recruitee", "applytojob.com": "JazzHR",
    }
    for domain, name in domains.items():
        if host == domain or host.endswith("." + domain):
            return name
    return ""


def public_job(job, *, verified=False):
    url = public_url(job.get("apply_url"))
    origin = "Verified employer listing" if verified else feed_origin(job)
    if not verified and origin not in ORIGINS:
        origin = "Official ATS feed"
    if verified and (not url or not job.get("company") or not job.get("title")):
        raise ValueError("A verified listing is missing an employer, title, or HTTPS URL")

    # The legacy shortlist can contain private assessments. Use public job fields
    # for display and recompute the score using the same keyword rubric as the collector.
    summary = "" if origin == "CSV baseline" else (job.get("summary") or "")[:620]
    score = fit_score(job["title"], summary)
    key = job.get("key")
    if verified:
        identity = f"{job['company']}\n{job.get('job_id')}\n{url}"
        key = "verified:" + hashlib.sha256(identity.encode()).hexdigest()[:20]
    return {
        "key": key,
        "title": job["title"],
        "company": job["company"],
        "job_id": "Not published" if origin in {"Jobicy feed", "Remotive feed"} else (job.get("job_id") or "Not published"),
        "location": job.get("location") or "",
        "experience": job.get("experience") or "",
        "apply_url": url,
        "source_url": url if origin == "Jobicy feed" else public_url(job.get("source_url")) or url,
        "summary": summary,
        "first_seen": job.get("first_seen") or "",
        "last_seen": job.get("verified_on" if verified else "last_seen") or job.get("first_seen") or "",
        "origin": origin,
        "posted_on": job.get("posted_on") or "",
        "ats": job.get("ats") or ats_name(url),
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
    for job in by_key.values():
        origin = job["origin"].removesuffix(" feed")
        if origin in PORTALS:
            job["portals"] = [origin]
            job["alert"] = True
        job["in_scope"] = eligible(job["title"], job["location"], job["summary"])
        job["cities"] = locations(job["location"])
    for row in verified.get("portal_jobs", []):
        try:
            job = portal_job(row)
        except ValueError:
            continue
        postings = list(posting_keys(job))
        previous = next((by_key[by_posting[p]] for p in postings if p in by_posting), None)
        if previous:
            previous.setdefault("portals", [])
            if row["portal"] not in previous["portals"]:
                previous["portals"].append(row["portal"])
            previous.setdefault("portal_links", {})[row["portal"]] = job["apply_url"]
            if previous.get("alert"):
                previous["last_seen"] = max(previous["last_seen"],job["last_seen"])
            continue
        job.update(in_scope=True, cities=locations(job["location"]))
        by_key[job["key"]] = job
        by_posting.update((posting, job["key"]) for posting in postings)
    for closure in verified.get("closed_jobs", []):
        closed_on = date.fromisoformat(closure["closed_on"]).isoformat()
        company = closure["company"].casefold().strip()
        job_id = closure.get("job_id", "").casefold()
        for job in by_key.values():
            same_id = job_id and job_id != "not published" and job["company"].casefold().strip() == company and job["job_id"].casefold() == job_id
            same_url = closure.get("apply_url") and public_url(closure["apply_url"]) == job["apply_url"]
            if (same_id or same_url) and (job["last_seen"] or "") <= closed_on:
                job.update(closed=True, closed_on=closed_on)
    return list(by_key.values())


def package_boards(output):
    """Export only job facts. A board outage must not block the dashboard."""
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timezone, timedelta
    from update_jobs import collect, experience_text

    dest = output / "data/boards"
    dest.mkdir(exist_ok=True)
    boards = [b for b in read_feed(ROOT / "data/boards.json")
              if b["ats"] in ("ashby", "greenhouse", "lever") and re.fullmatch(r"[a-zA-Z0-9_-]+", b["slug"])]

    def snapshot(board):
        path = dest / (board["slug"] + ".json")
        try:
            rows = []
            for job in collect(board):
                link = public_url(job["url"])
                if not link or not job["title"]:
                    continue
                rows.append(dict(title=job["title"], location=job["location"],
                                 job_id=job["platform_id"], apply_url=link, origin=board["ats"],
                                 experience=experience_text(job["description"])))
            stamp = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M")
            path.write_text(json.dumps(dict(company=board["company"], asof=stamp, rows=rows),
                                       ensure_ascii=False), encoding="utf-8")
            print("Scout", board["company"], len(rows))
        except Exception as exc:
            print("Board unavailable", board["company"], type(exc).__name__)

    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(snapshot, boards))


def himalayas_snapshot(output):
    """Keep a dated backup of public facts if browser or Worker requests fail."""
    from datetime import datetime, timezone
    from update_jobs import get_json, experience_text, clean
    now = datetime.now(timezone.utc)
    rows = []
    pages = 0
    for page in range(1, 21):
        try:
            data = get_json(f"https://himalayas.app/jobs/api/search?country=IN&sort=recent&page={page}")
            items = data["jobs"]
            if not isinstance(items, list):
                break
            pages += 1
            for item in items:
                countries = item.get("locationRestrictions") or []
                if countries and not any(c in ("IN", "India") for c in countries):
                    continue
                published = int(item.get("pubDate") or 0)
                if now.timestamp()-published > 14*86400 or (item.get("expiryDate") and int(item["expiryDate"]) <= now.timestamp()):
                    continue
                link = item.get("guid") or ""
                if not link.startswith("https://himalayas.app/") or not item.get("title"):
                    continue
                text = clean(item.get("description") or item.get("excerpt") or "")
                rows.append(dict(title=item["title"],companyName=item.get("companyName"),guid=link,
                                 locationRestrictions=countries,pubDate=published,expiryDate=item.get("expiryDate"),
                                 experience=experience_text(text),excerpt=text[:350]))
            if not items or page*20 >= data.get("totalCount",100000):
                break
        except Exception as exc:
            print("Himalayas backup",type(exc).__name__)
            break
    if pages and rows:
        (output/"data/boards/himalayas.json").write_text(json.dumps(dict(asof=now.isoformat(),pages=pages,jobs=rows)),encoding="utf-8")
        print("Himalayas India backup",len(rows))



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
    if verified.get("portal_scan"):
        metadata["portal_scan"] = date.fromisoformat(verified["portal_scan"]).isoformat()
    if verified.get("ats_scan"):
        metadata["ats_scan"] = date.fromisoformat(verified["ats_scan"]).isoformat()
        metadata["ats_coverage"] = verified.get("ats_coverage", {})
    metadata["jobs"] = merge_jobs(legacy, collector, verified)
    output = ROOT / "_site"
    (output / "data").mkdir(parents=True, exist_ok=True)
    for asset in ("index.html", "app.js", "style.css"):
        shutil.copyfile(ROOT / asset, output / asset)
    # Only front-end changes need a new browser release, not each data refresh.
    release = hashlib.sha256(b"".join((ROOT / name).read_bytes() for name in
                                      ("index.html", "app.js", "style.css"))).hexdigest()[:16]
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    page = re.sub(r"\?v=\d+", "?v=" + release, page)
    page = page.replace('<html lang="en"', f'<html lang="en" data-release="{release}"')
    (output / "index.html").write_text(page, encoding="utf-8")
    (output / "release.json").write_text(json.dumps({"release":release}), encoding="utf-8")
    (output / "data/jobs.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    india = ROOT / "data/india-search.json"
    if india.exists():
        shutil.copyfile(india, output / "data/india-search.json")
    else:
        (output / "data/india-search.json").write_text('{"jobs":[],"coverage":{}}', encoding="utf-8")
    print(f"Packaged {len(metadata['jobs'])} public job listings")


if __name__ == "__main__":
    main()
