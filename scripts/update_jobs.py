#!/usr/bin/env python3
"""Career Radar ATS collector. Python standard library only."""
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()
CITY = re.compile(r"\b(bengaluru|bangalore|hyderabad|chennai|coimbatore)\b", re.I)
REMOTE = re.compile(r"\b(remote|work from home|wfh)\b", re.I)
INDIA = re.compile(r"\bindia\b", re.I)
TARGET = re.compile(
    r"\b(ai|a\.i|gen[ -]?ai|artificial intelligence|machine[ -]learning|ml|mlops|"
    r"llms?|large language models?|nlp|deep learning|computer vision|agentic|"
    r"rag|retrieval[ -]augmented|python(?:[23])?|fastapi|django|flask|pytorch|data scien(?:ce|tist)|data analy(?:st|tics))\b", re.I
)
ENGINEERING = re.compile(r"\b(engineer|developer|programmer|scientist|backend|software)\b", re.I)
CORE_SKILL = re.compile(r"\b(python|fastapi|django|pytorch|genai|llms?|machine learning)\b", re.I)


def locations(value):
    cities = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru",
              "hyderabad": "Hyderabad", "chennai": "Chennai", "coimbatore": "Coimbatore"}
    result = {cities[m.lower()] for m in CITY.findall(value)}
    if REMOTE.search(value) and (INDIA.search(value) or result) and not re.search(
        r"\b(hybrid|non[- ]remote|no remote|not remote|on[- ]?site)\b", value, re.I
    ):
        result.add("Remote India")
    return sorted(result)


def india_remote(region):
    return bool(re.search(r"\b(india|worldwide|anywhere|global)\b", region, re.I))


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", str(s or ""))).strip()

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CareerRadar/1.0 (public ATS board collector)", "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=23) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code not in (408, 409, 500, 502, 503, 504) or attempt == 2:
                raise
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
        time.sleep(2 ** (attempt + 1))

def fit_score(title, description):
    t = (title+" "+description[:3000]).lower()
    score = 58
    for pattern, points in [(r"\bpython\b",10),(r"\bfastapi\b",10),(r"\b(rag|retrieval.augmented)\b",9),(r"\b(mcp|agentic|agents?)\b",9),(r"\b(azure|cosmos db)\b",6),(r"\b(llms?|large language models?|genai|generative ai)\b",8),(r"\b(machine learning|ml|data science|data scientist)\b",6),(r"\b(api|backend)\b",5)]:
        if re.search(pattern,t): score+=points
    if re.search(r"\b(senior|sr|staff|principal|manager|architect|director|lead|head)\b", title, re.I):
        return min(69,score)
    return min(96,score)

def eligible(title, location, description):
    if not locations(location):
        return False
    if re.search(r"\b(ukraine|europe|us|usa|uk|canada|emea|eu|latam)[ -]+only\b", title, re.I):
        return False
    if TARGET.search(title):
        return True
    if not ENGINEERING.search(title):
        return False
    intro = description[:620]
    return bool(CORE_SKILL.search(intro) and (
        re.search(r"\b(?:using|in|with|stack:|requires?|skills?|fluent in)\s+(?:strong\s+)?python\b", intro, re.I)
        or re.search(r"\b(?:fastapi|django|pytorch|genai|fine.tune llms?|llm / genai)\b", intro, re.I)
    ))


def collect(board):
    ats=board["ats"];slug=board["slug"];company=board["company"]
    if ats=="ashby":
        data=get_json("https://api.ashbyhq.com/posting-api/job-board/"+slug)
        items=data.get("jobs",[])
        for j in items:
            if j.get("isListed") is False: continue
            yield dict(title=j.get("title",""),location=", ".join(dict.fromkeys(filter(None, [j.get("location")] + [x.get("location") for x in j.get("secondaryLocations") or []]))),description=clean(j.get("descriptionPlain") or j.get("descriptionHtml")),url=j.get("jobUrl") or j.get("applyUrl",""),job_id="Not published",platform_id=j.get("id",""),company=company,work_mode=j.get("workplaceType"),isRemote=j.get("isRemote"),date=j.get("publishedAt"))
    elif ats=="lever":
        items=get_json("https://api.lever.co/v0/postings/"+slug+"?mode=json")
        for j in items:
            cat=j.get("categories") or {}
            yield dict(title=j.get("text",""),location=", ".join(cat.get("allLocations") or [cat.get("location","")]),description=clean(j.get("descriptionPlain") or j.get("description"))+" "+" ".join(clean(item.get("content")) for item in j.get("lists") or []),url=j.get("hostedUrl",""),job_id="Not published",platform_id=j.get("id",""),company=company,work_mode=j.get("workplaceType"),isRemote=j.get("isRemote"),date=j.get("publishedAt"))
    elif ats=="greenhouse":
        data=get_json("https://boards-api.greenhouse.io/v1/boards/"+slug+"/jobs?content=true")
        for j in data.get("jobs",[]):
            yield dict(title=j.get("title",""),location=(j.get("location") or {}).get("name",""),description=clean(j.get("content","")),url=j.get("absolute_url",""),job_id=str(j.get("id") or "Not published"),platform_id=str(j.get("id") or ""),company=company)

    elif ats=="remotive":
        data=get_json("https://remotive.com/api/remote-jobs")
        for j in data.get("jobs",[]):
            region=str(j.get("candidate_required_location") or "")
            if not india_remote(region): continue
            yield dict(title=j.get("title",""),location="Remote - India" if re.search(r"india",region,re.I) else "Remote - India (worldwide feed, confirm eligibility)",description=clean(j.get("description")),url=j.get("url",""),job_id=str(j.get("id") or "Not published"),platform_id=str(j.get("id") or ""),company=j.get("company_name") or "Unknown company")
    elif ats=="himalayas":
        seen=set()
        # Walk recent India results without restricting to a few query terms.
        # Also retrieve older matches that surface late in keyword searches.
        now = dt.datetime.now(dt.timezone.utc).timestamp()
        terms = ("", "python", "ai engineer", "machine learning", "generative ai")
        for query in terms:
            for page in range(1, 21 if not query else 3):
                url="https://himalayas.app/jobs/api/search?"+urllib.parse.urlencode({"country":"IN","sort":"recent","page":page, **({"q":query} if query else {})})
                data=get_json(url)
                items=data.get("jobs",[])
                if not items:break
                for j in items:
                    countries = j.get("locationRestrictions") or []
                    if countries and not any(c in ("IN", "India") for c in countries): continue
                    if j.get("expiryDate") and int(j["expiryDate"]) < now: continue
                    uid=str(j.get("guid") or j.get("applicationLink") or "")
                    if uid in seen:continue
                    seen.add(uid)
                    yield dict(title=j.get("title",""),location="Remote - India",description=clean(j.get("description") or j.get("excerpt")),url=j.get("guid") or j.get("applicationLink") or "",job_id="Not published",platform_id=uid,company=j.get("companyName") or "Unknown company",source_url=j.get("guid") or "https://himalayas.app")

                if page * data.get("limit", 20) >= data.get("totalCount", 100000): break
                if not query and max(int(j.get("pubDate") or 0) for j in items) < now - 7*86400: break

    elif ats=="jobicy":
        seen=set()
        # Public, keyless Jobicy feed. Only remote listings that appear eligible for India.
        for term in ("python","artificial intelligence","machine learning","backend","generative ai"):
            data=get_json("https://jobicy.com/api/v2/remote-jobs?"+urllib.parse.urlencode({"count":100,"tag":term}))
            for j in data.get("jobs",[]):
                ident=str(j.get("id") or j.get("jobSlug") or "")
                if not ident or ident in seen: continue
                seen.add(ident)
                geo=str(j.get("jobGeo") or "")
                # Exclude region-limited posts clearly outside India.
                if not india_remote(geo): continue
                yield dict(title=j.get("jobTitle",""),location="Remote - India (verify employer eligibility)",description=clean(j.get("jobDescription") or j.get("jobExcerpt")),url=j.get("url") or "",job_id="Not published",platform_id=ident,company=j.get("companyName") or "Unknown company",source_url="https://jobicy.com")

def feed_origin(job):
    """Repair older Jobicy imports while retaining tracker keys and dates."""
    origin = job.get("origin")
    if origin in (None, "Official ATS feed", "Jobicy feed"):
        link = urllib.parse.urlsplit(job.get("apply_url") or "")
        if link.hostname in {"jobicy.com", "www.jobicy.com"} and link.path.startswith("/jobs/"):
            return "Jobicy feed"
    return origin


def link_key(url):
    parts = urllib.parse.urlsplit(url)
    ids = sorted((k.lower(), v) for k, v in urllib.parse.parse_qsl(parts.query)
                 if k.lower() in {"gh_jid", "jobid", "job_id", "jid", "jk"})
    return (parts.hostname, parts.path.rstrip("/"), tuple(ids))


def experience_text(text):
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html.unescape(text or "")))
    values = []
    for m in re.finditer(r"\b(?:(?:at least|minimum(?: of)?|up to)\s+)?\d{1,2}(?:\.\d)?\+?(?:\s*(?:-|–|—|to)\s*\d{1,2}\+?)?\s*(?:years?|yrs?|months?)\b", text, re.I):
        before, after = text[max(0, m.start()-45):m.start()], text[m.end():m.end()+90]
        if re.match(r"\s*(?:of age|old|ago|of (?:growth|history|service)|parental|paid leave)", after, re.I):
            continue
        if (re.search(r"(experience|exp|qualifications|requirements|minimum|must have)\W{0,12}$", before, re.I)
                or re.match(r"(?:['’]s?)?\s*(?:of\s+)?(?:(?:\S+\s+){0,6}experience\b|working|developing|building|in\s+(?:a |an |the )?(?:similar|related|software|engineering|technical))", after, re.I)):
            values.append(m.group() + (" (preferred)" if re.search(r"preferred\s*:?\s*$", before, re.I) or re.match(r"\s*(?:of )?experience (?:is )?preferred",after,re.I) else ""))
    if values:
        return " · ".join(list(dict.fromkeys(values))[:4])
    return "No experience required" if re.search(r"no (prior )?experience (is )?(needed|required)", text,re.I) else "Not specified in available text"


def main():
    boards=json.loads((ROOT/"data/boards.json").read_text(encoding="utf-8"))
    legacy = ROOT / "data/jobs.json"
    target = ROOT / "data/collector-jobs.json"
    saved = {}
    for source in (legacy, target):
        if source.exists():
            jobs = json.loads(source.read_text(encoding="utf-8")).get("jobs", [])
            saved.update((job["key"], job) for job in jobs if job.get("key"))
    for job in saved.values():
        job["origin"] = feed_origin(job)
    # Deduplicate by canonical HTTPS URL, and avoid matching baseline URLs by URL
    urls={link_key(j["apply_url"]):j["key"] for j in saved.values() if j.get("apply_url")}
    added=0;ok=0;errors=[];scanned=0
    for board in boards:
        try:
            count=0
            # Keep valid results from earlier pages if a later request fails.
            for raw in collect(board):
                scanned+=1
                count+=1
                title=raw["title"];location=raw["location"];description=raw["description"];url=raw["url"]
                if not eligible(title,location,description):continue
                if not url.startswith("https://"):continue
                normalized=link_key(url)
                if normalized in urls:
                    existing_job=saved[urls[normalized]]
                    existing_job["last_seen"]=TODAY
                    if existing_job.get("origin") != "CSV baseline" and description:
                        existing_job["experience"] = experience_text(description)
                    if existing_job.get("origin")!="CSV baseline":existing_job["status"]=("Listed on "+board["company"]+" at last sync" if board["ats"] in ("remotive","himalayas","jobicy") else "Listed on official ATS at last sync")
                    continue
                key="ats:"+board["ats"]+":"+board["slug"]+":"+str(raw["platform_id"] or url.split("?")[0])
                if key in saved:
                    saved[key]["last_seen"]=TODAY
                    saved[key]["status"]=("Listed on "+board["company"]+" at last sync" if board["ats"] in ("remotive","himalayas","jobicy") else "Listed on official ATS at last sync")
                    continue
                score=fit_score(title,description)
                cat="Apply First" if score>=85 else "Good Match" if score>=70 else "Stretch"
                saved[key]=dict(key=key,title=title,company=raw["company"],job_id=raw["job_id"],platform_id=str(raw["platform_id"]),location=location,experience=experience_text(description),summary=description[:620],apply_url=url,fit=score,category=cat,role_focus="AI / Python Engineering",first_seen=TODAY,last_seen=TODAY,origin=(board["company"]+" feed" if board["ats"] in ("remotive","himalayas","jobicy") else "Official ATS feed"),source_url=raw.get("source_url",""))
                urls[normalized]=key;added+=1
            ok+=1
            print(f"{board['company']}: {count} total board listings")
        except Exception as exc:
            errors.append(f"{board['company']}: {type(exc).__name__}: {exc}")
            print(errors[-1],file=sys.stderr)
    public_fields = ("key", "title", "company", "job_id", "location", "experience",
                     "summary", "apply_url", "first_seen", "last_seen", "origin", "source_url")
    public_jobs = [
        {field: job.get(field, "") for field in public_fields}
        for job in saved.values() if job.get("origin") != "CSV baseline"
    ]
    result=dict(updated_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),sources_ok=ok,sources_total=len(boards),sources_failed=[error.partition(":")[0] for error in errors],scanned_posts=scanned,new_jobs=added,jobs=public_jobs)
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Total tracked {len(saved)}, new {added}, feeds OK {ok}/{len(boards)}")
    if ok==0:print("WARNING: no live employer feeds were available; only baseline/history displayed.",file=sys.stderr)

if __name__=="__main__":main()
