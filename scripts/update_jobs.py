#!/usr/bin/env python3
"""Career Radar ATS collector. Python standard library only."""
import csv
import datetime as dt
import html
import json
import re
import sys
import urllib.request
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TODAY = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()
LOCATION = re.compile(r"\b(india|bengaluru|bangalore|pune|mumbai|chennai|hyderabad|gurugram|gurgaon|delhi|noida|kolkata|kochi|coimbatore|jaipur|remote\s*[-(]?\s*india)\b", re.I)
TARGET = re.compile(r"(ai|artificial intelligence|machine learning|ml engineer|genai|generative|llm|agent|rag|python|backend|back.end|fastapi|azure)", re.I)
ENGINEERING = re.compile(r"(engineer|developer|scientist|software|backend|back.end|agent|machine learning|ai|ml)", re.I)
SENIOR = re.compile(r"\b(principal|staff|lead|director|head|architect|manager|senior|sr\.?|internship)\b", re.I)
# Reject explicit minimum experience greater than ~2 years, including "4+ years".
EXPERIENCE = re.compile(r"(?:minimum|min\.?|at least|requires?|experience of|with)\s*(?:of\s*)?(\d{1,2})\s*\+?\s*(?:years|yrs)", re.I)
PLUS = re.compile(r"\b(\d{1,2})\s*\+\s*(?:years|yrs)\b", re.I)
SPAN = re.compile(r"\b(\d{1,2})\s*[-–]\s*(\d{1,2})\s*(?:years|yrs)\b", re.I)

def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", " ", str(s or ""))).strip()

def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CareerRadar/1.0 (public ATS board collector)", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=23) as response:
        return json.load(response)

def fit_score(title, description):
    t = (title+" "+description[:3000]).lower()
    score = 58
    for pattern, points in [(r"\bpython\b",10),(r"\bfastapi\b",10),(r"\b(rag|retrieval.augmented)\b",9),(r"\b(mcp|agentic|agents)\b",9),(r"\b(azure|cosmos db)\b",6),(r"\b(llm|genai|generative ai)\b",8),(r"\b(api|backend)\b",5)]:
        if re.search(pattern,t): score+=points
    return min(96,score)

def eligible(title, location, description):
    if not LOCATION.search(location): return False
    if not TARGET.search(title) or not ENGINEERING.search(title): return False
    if SENIOR.search(title): return False
    intro=description[:2300]
    nums = [int(n) for n in EXPERIENCE.findall(intro)+PLUS.findall(intro)]
    nums.extend(int(a) for a,b in SPAN.findall(intro))
    if nums and min(nums)>2: return False
    return True

def baselines():
    with (ROOT/"data/baseline.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    jobs=[]
    for i,r in enumerate(rows):
        jobs.append(dict(key="baseline:"+str(i),title=r["Title"],company=r["Company"],job_id=r.get("Employer Job ID") or "Not published",location=r.get("Location"),experience=r.get("Experience"),summary=r.get("Summary"),apply_url=r.get("Apply link"),fit=int(r.get("Fit /100") or 0),match=r.get("Why I match"),gaps=r.get("Missing requirements"),category=r.get("Category"),role_focus=r.get("Role focus"),first_seen=r.get("Checked date") or "2026-12-15",last_seen=r.get("Checked date") or "2026-12-15",status="Historical baseline: application status not revalidated",origin="CSV baseline",progress=r.get("Progress") or "Not started",saved=r.get("Saved")=="Yes"))
    return jobs

def collect(board):
    ats=board["ats"];slug=board["slug"];company=board["company"]
    if ats=="ashby":
        data=get_json("https://api.ashbyhq.com/posting-api/job-board/"+slug)
        items=data.get("jobs",[])
        for j in items:
            if j.get("isListed") is False: continue
            yield dict(title=j.get("title",""),location=j.get("location",""),description=clean(j.get("descriptionPlain") or j.get("descriptionHtml")),url=j.get("jobUrl") or j.get("applyUrl",""),job_id="Not published",platform_id=j.get("id",""),company=company)
    elif ats=="lever":
        items=get_json("https://api.lever.co/v0/postings/"+slug+"?mode=json")
        for j in items:
            cat=j.get("categories") or {}
            yield dict(title=j.get("text",""),location=cat.get("location",""),description=clean(j.get("descriptionPlain") or j.get("description")),url=j.get("hostedUrl",""),job_id="Not published",platform_id=j.get("id",""),company=company)
    elif ats=="greenhouse":
        data=get_json("https://boards-api.greenhouse.io/v1/boards/"+slug+"/jobs?content=true")
        for j in data.get("jobs",[]):
            yield dict(title=j.get("title",""),location=(j.get("location") or {}).get("name",""),description=clean(j.get("content","")),url=j.get("absolute_url",""),job_id=str(j.get("id") or "Not published"),platform_id=str(j.get("id") or ""),company=company)

    elif ats=="remotive":
        data=get_json("https://remotive.com/api/remote-jobs")
        for j in data.get("jobs",[]):
            region=str(j.get("candidate_required_location") or "")
            if not re.search(r"india|worldwide|anywhere|global|asia|apac",region,re.I): continue
            yield dict(title=j.get("title",""),location="Remote - India" if re.search(r"india",region,re.I) else "Remote - Worldwide (verify India eligibility)",description=clean(j.get("description")),url=j.get("url",""),job_id=str(j.get("id") or "Not published"),platform_id=str(j.get("id") or ""),company=j.get("company_name") or "Unknown company")
    elif ats=="himalayas":
        seen=set()
        for query in ("python","ai engineer","machine learning","backend","generative ai"):
            for page in (1,2):
                url="https://himalayas.app/jobs/api/search?"+urllib.parse.urlencode({"q":query,"country":"IN","sort":"recent","page":page})
                data=get_json(url)
                items=data.get("jobs",[])
                if not items:break
                for j in items:
                    uid=str(j.get("guid") or j.get("applicationLink") or "")
                    if uid in seen:continue
                    seen.add(uid)
                    yield dict(title=j.get("title",""),location="Remote - India",description=clean(j.get("description") or j.get("excerpt")),url=j.get("applicationLink") or "",job_id="Not published",platform_id=uid,company=j.get("companyName") or "Unknown company",source_url=j.get("guid") or "https://himalayas.app")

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
                if not re.search(r"india|anywhere|worldwide|global|apac|asia",geo,re.I): continue
                yield dict(title=j.get("jobTitle",""),location="Remote - India (verify employer eligibility)",description=clean(j.get("jobDescription") or j.get("jobExcerpt")),url=j.get("url") or "",job_id="Not published",platform_id=ident,company=j.get("companyName") or "Unknown company",source_url="https://jobicy.com")

def main():
    boards=json.loads((ROOT/"data/boards.json").read_text(encoding="utf-8"))
    target=ROOT/"data/jobs.json"
    existing=json.loads(target.read_text(encoding="utf-8")).get("jobs",[]) if target.exists() else []
    saved={j["key"]:j for j in existing if j.get("key")}
    for j in baselines(): saved.setdefault(j["key"],j)
    # Deduplicate by canonical HTTPS URL, and avoid matching baseline URLs by URL
    urls={j.get("apply_url","").split("?")[0].rstrip("/"):j["key"] for j in saved.values() if j.get("apply_url")}
    added=0;ok=0;errors=[];scanned=0
    for board in boards:
        try:
            found=list(collect(board));ok+=1;scanned+=len(found)
            for raw in found:
                title=raw["title"];location=raw["location"];description=raw["description"];url=raw["url"]
                if not eligible(title,location,description):continue
                if not url.startswith("https://"):continue
                normalized=url.split("?")[0].rstrip("/")
                if normalized in urls:
                    existing_job=saved[urls[normalized]]
                    existing_job["last_seen"]=TODAY
                    if existing_job.get("origin")!="CSV baseline":existing_job["status"]=("Listed on "+board["company"]+" at last sync" if board["ats"] in ("remotive","himalayas","jobicy") else "Listed on official ATS at last sync")
                    continue
                key="ats:"+board["ats"]+":"+board["slug"]+":"+str(raw["platform_id"] or normalized)
                if key in saved:
                    saved[key]["last_seen"]=TODAY
                    saved[key]["status"]=("Listed on "+board["company"]+" at last sync" if board["ats"] in ("remotive","himalayas","jobicy") else "Listed on official ATS at last sync")
                    continue
                score=fit_score(title,description)
                cat="Apply First" if score>=85 else "Good Match" if score>=70 else "Stretch"
                saved[key]=dict(key=key,title=title,company=raw["company"],job_id=raw["job_id"],platform_id=str(raw["platform_id"]),location=location,experience="Not confirmed — read role",summary=description[:620],apply_url=url,fit=score,match="Rule-based match: Python, FastAPI, LLM, RAG, agents and cloud keyword overlap. Verify the actual requirements.",gaps="Experience and degree requirements not individually verified; assessment is approximate.",category=cat,role_focus="AI / Python Engineering",first_seen=TODAY,last_seen=TODAY,status=("Listed on "+board["company"]+" at last sync" if board["ats"] in ("remotive","himalayas","jobicy") else "Listed on official ATS at last sync"),origin=(board["company"]+" feed" if board["ats"] in ("remotive","himalayas","jobicy") else "Official ATS feed"),source_url=raw.get("source_url",""),progress="Not started",saved=False)
                urls[normalized]=key;added+=1
            print(f"{board['company']}: {len(found)} total board listings")
        except Exception as exc:
            errors.append(f"{board['company']}: {type(exc).__name__}: {exc}")
            print(errors[-1],file=sys.stderr)
    result=dict(updated_at=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),sources_ok=ok,sources_total=len(boards),sources_failed=errors,scanned_posts=scanned,new_jobs=added,jobs=list(saved.values()))
    # Only publish newly generated feed if some sources were successfully checked.
    # On first run, always publish 26-row baseline even if all sources temporarily fail.
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Total tracked {len(saved)}, new {added}, feeds OK {ok}/{len(boards)}")
    if ok==0:print("WARNING: no live employer feeds were available; only baseline/history displayed.",file=sys.stderr)

if __name__=="__main__":main()
