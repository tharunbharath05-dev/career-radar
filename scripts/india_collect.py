"""Bounded manual job discovery using vendored MIT India search adapters.
No LLM, credentials, personal data, login automation or remote feeds.
"""
import concurrent.futures as cf
from collections import Counter
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/ai-job-search-india"
OUT = ROOT / "data/india-search.json"
CITIES = re.compile(r"\b(?:india|bengaluru|bangalore|chennai|hyderabad|coimbatore|pune|mumbai|navi mumbai|delhi|ncr|gurugram|gurgaon|noida|kolkata|ahmedabad|kochi|cochin|trivandrum|thiruvananthapuram|mysuru|mysore|indore|jaipur|chandigarh|bhubaneswar|vadodara|surat|nagpur|lucknow|visakhapatnam|vizag|vijayawada|mangalore|mangaluru|trichy|tiruchirappalli|madurai|goa|guwahati|patna|rajkot|ranchi|dehradun|kolhapur|salem|tirupati|tamil nadu|karnataka|telangana|maharashtra|kerala|gujarat|uttar pradesh)\b", re.I)
REMOTE = re.compile(r"\b(?:remote|work from home|wfh|work from anywhere)\b", re.I)
HYBRID = re.compile(r"\b(?:hybrid|on[- ]?site|on[- ]?premise|office[- ]based|work from office)\b", re.I)
ROLE = re.compile(r"\b(?:gen[ -]?ai|generative ai|agentic|llms?|rag|artificial intelligence|ai|machine learning|ml|data scientist|data science|data analyst|python|fastapi|langchain|langgraph|mcp)\b", re.I)
NONTECH = re.compile(r"\b(?:sales|recruiter|marketing|annotation|annotator|trainer|rater|labeling|labelling|writer|designer|legal|finance|auditor|human resources|data entry|business development|benefit verification|seo|mentor|instructor|teacher|tutor|content|field engineer|social media|social growth|vice president|product manager)\b", re.I)
SENIOR = re.compile(r"\b(?:senior|sr\.?|staff|principal|lead|architect|manager|director|head)\b", re.I)
SOURCES = {
 "Instahyre": "instahyre", "Cutshort": "cutshort", "Hirist": "hirist",
 "ProtocolJobs": "protocoljobs", "Freehire": "freehire", "Randstad India": "randstad-india", "IIMJobs": "iimjobs",
}
QUERIES = ["AI engineer", "generative AI", "Python developer", "data scientist"]
MANUAL = ["LinkedIn Jobs", "LinkedIn hiring posts", "Naukri", "Indeed India", "Foundit", "Glassdoor", "Shine", "Wellfound", "TimesJobs", "Freshersworld", "Internshala", "Unstop", "Hirect", "Google Jobs", "SimplyHired", "Jooble", "Adzuna", "Talent.com", "Jora", "Jobrapido"]
def date_ist():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat()
def compact(value, limit=500):
    if not isinstance(value, (str,int,float)): return ""
    return re.sub(r"\s+", " ", str(value)).strip()[:limit]
def safe_url(value):
    try:
        u=urlsplit(value)
        if u.scheme!="https" or not u.hostname or u.username or u.password: return ""
        q=urlencode([(k,v) for k,v in parse_qsl(u.query) if k.lower() in {"jk","jl","jobid","job_id","gh_jid","jid","pid","jobseqno","rrid"} and re.fullmatch(r"[\w.\-]+",v)])
        return urlunsplit((u.scheme,u.netloc,u.path.rstrip("/"),q,""))
    except (ValueError,TypeError): return ""
def canonical_identity(value):
    url=safe_url(value)
    if not url: return ""
    u=urlsplit(url)
    host=u.hostname.removeprefix("www.")
    if host in {"boards.greenhouse.io","job-boards.greenhouse.io"}: host="boards.greenhouse.io"
    path=u.path
    if any(host.endswith(d) for d in ("ashbyhq.com","lever.co","myworkdayjobs.com","smartrecruiters.com","greenhouse.io")):
        path=re.sub(r"/(?:apply|application)$","",path,flags=re.I)
    return urlunsplit(("https",host,path,urlencode(sorted(parse_qsl(u.query))),""))

def source_failure(exc):
    # Do not publish raw stderr (it can include remote response bodies or arbitrary text).
    if isinstance(exc, subprocess.TimeoutExpired): return "Request timed out"
    if isinstance(exc, subprocess.CalledProcessError):
        raw=str(exc.stderr or "")
        m=re.search(r"(?:HTTP|status|failed:|fetch failed:)\s*([45]\d{2})",raw,re.I)
        if m: return "HTTP "+m.group(1)
        if re.search(r"BAD_LOCATION|BAD_ARG|BAD_CMD",raw): return "Connector argument rejected"
        if re.search(r"fetch failed|could not reach|ECONN|ENOTFOUND|network",raw,re.I): return "Network connection failed"
        if re.search(r"JSON|parse|Unexpected token|SyntaxError",raw,re.I): return "Unexpected response format"
        return "Connector exited with error "+str(exc.returncode)
    if isinstance(exc,HTTPError): return "HTTP "+str(exc.code)
    if isinstance(exc,URLError): return "Network connection failed"
    if isinstance(exc,(ValueError,TypeError,KeyError)): return "Unexpected response format"
    return type(exc).__name__

def experience_state(experience):
    s=compact(experience)
    vals=[float(x) / (12 if unit.lower().startswith("m") else 1) for x, unit in re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:[-–—]|to)?\s*(?:\d+(?:\.\d+)?\s*\+?\s*)?(years?|yrs?|months?|mos?)",s,re.I)]
    if vals: return "excluded" if max(vals)>3 else "stretch" if max(vals)>=2 else "match"
    return "match" if re.search(r"fresher|no experience|entry.level|graduate",s,re.I) else "review"
def known_date(value):
    try: return dt.date.fromisoformat(compact(value,40)[:10])
    except ValueError: return None
def is_stale(value):
    d=known_date(value)
    return bool(d and (dt.date.fromisoformat(date_ist())-d).days>14)
def normalize(source, r, rejects=None, portal=True):
    def reject(reason):
        if rejects is not None: rejects[reason]+=1
        return None
    title, company, location=(compact(r.get(k)) for k in ("title","company","location"))
    mode=compact(r.get("work_mode") or r.get("workplaceType"))
    if mode.lower()=="office": mode="Onsite"
    if source=="Randstad India" and not company: company="Randstad India (client not disclosed)"
    if not location and source=="Freehire" and any(str(country).lower() in ("in","india") for country in (r.get("countries") or [])):
        location=", ".join(compact(x) for x in (r.get("cities") or []) if compact(x)) or "India (city not specified)"
    if not title or not company: return reject("missing title/company")
    if REMOTE.search(mode) or REMOTE.search(location) or REMOTE.search(title) or r.get("isRemote") is True: return reject("remote")
    if re.search(r"\b(?:fully remote|100% remote|work from anywhere)\b",compact(r.get("description"),10000),re.I): return reject("remote")
    if not CITIES.search(location): return reject("non-India/unknown location")
    if not ROLE.search(title) or NONTECH.search(title): return reject("role mismatch")
    if SENIOR.search(title) or re.search(r"\b(?:senior|staff|principal|lead|executive|director|manager)\b",compact(r.get("seniority")),re.I): return reject("senior")
    if re.search(r"\b(?:usa|united states|united kingdom|canada|australia|europe)\b",location,re.I) and not re.search(r"\bindia\b",location,re.I): return reject("non-India location")
    if portal and is_stale(r.get("date")): return reject("posted over 14 days ago")
    expiry=known_date(r.get("validThrough"))
    if expiry and expiry < dt.date.fromisoformat(date_ist()): return reject("expired")
    url=safe_url(r.get("url"))
    if not url and source=="Freehire" and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]{0,250}",compact(r.get("id"),251)):
        url="https://freehire.dev/jobs/"+r["id"]
    if not url: return reject("invalid/missing link")
    exp=r.get("experience")
    if isinstance(exp,dict):
        exp=f'{exp.get("minValue")}–{exp.get("maxValue")} years' if exp.get("minValue") is not None and exp.get("maxValue") is not None else f'{exp["minValue"]}+ years' if exp.get("minValue") is not None else ""
    elif r.get("minExp") is not None:
        exp=f'{r["minExp"]}–{r["maxExp"]} years' if r.get("maxExp") is not None else f'{r["minExp"]}+ years'
    title_exp=re.search(r"\b\d{1,2}(?:\.\d)?\+?(?:\s*[-–—]\s*\d{1,2}\+?)?\s*(?:years?|yrs?|months?)\b",title,re.I)
    if not exp and r.get("description"):
        from update_jobs import experience_text
        exp=experience_text(r["description"])
    if title_exp:
        if experience_state(title_exp.group())=="excluded": return reject("experience exceeds 3 years")
        if not exp or "not specified" in exp.lower(): exp=title_exp.group()
    exp=compact(exp)
    if experience_state(exp)=="excluded": return reject("experience exceeds 3 years")
    key="india:"+hashlib.sha256(canonical_identity(url).encode()).hexdigest()[:20]
    raw_skills=r.get("skills") or r.get("keywords") or r.get("tags") or []
    if isinstance(raw_skills,str): raw_skills=raw_skills.split(",")
    skills=[compact(s,60) for s in raw_skills if isinstance(s,str)][:20]
    # Only public vacancy fields. No descriptions, emails, private/contact or tracking data in publishing.
    if any("@" in x for x in [title,company,location,exp]): return None
    posted=compact(r.get("date"),40)
    if not re.match(r"^\d{4}-\d{2}-\d{2}",posted): posted=""
    today=date_ist()
    return dict(key=key,title=title,company=company,location=location,experience=exp or "Not specified",work_mode=mode or ("Hybrid/onsite" if HYBRID.search(location) else "Not stated"),apply_url=url,job_id=compact(r.get("id"),80) or "Not published",first_seen=today,last_seen=today,posted_on=posted[:10],origin=source+" search",portals=[source],alert=True,summary=", ".join(s for s in skills if "@" not in s),status="Returned by portal; verify vacancy and requirements")
def safe_env():
    return {k:v for k,v in os.environ.items() if k in {"PATH","SystemRoot","WINDIR","HOME","USERPROFILE","TEMP","TMP","TMPDIR","LANG","LC_ALL"}}
def scan_source(source, slug):
    # Small bounded personal-use search; never retry blocks externally.
    node=shutil.which("node")
    if not node: return [], {"state":"Unavailable","detail":"Node.js 24+ not installed","count":0}
    rows={}; attempted=0; failures=[]; received=0; rejects=Counter()
    queries=[["--query",q] for q in QUERIES]
    if slug=="freehire": queries=[["--query",q,"--country","IN","--remote",mode] for q in ("AI","Python") for mode in ("onsite","hybrid")]
    if slug=="protocoljobs": queries=[["--domain","ml/ai","--location",city] for city in ("Bengaluru","Pune","Hyderabad","Delhi NCR")]
    if slug=="instahyre": queries=[["--query","Python"],["--query","Machine Learning"],["--location","Bangalore"],["--location","Hyderabad"]]
    if slug=="randstad-india": queries=[["--query",q,"--location",city] for q,city in (("Python","Bengaluru"),("AI","Hyderabad"),("data scientist","Pune"),("machine learning","Chennai"))]
    for query in queries:
        attempted+=1
        args=[node,str(VENDOR/slug/"cli.ts"),"search",*query,"--jobage","14","--limit","20","--format","json"]
        if slug=="iimjobs": args += ["--maxexp","3"]
        try:
            p=subprocess.run(args,capture_output=True,text=True,timeout=45,check=True,env=safe_env(),cwd=ROOT)
            payload=json.loads(p.stdout)
            results=payload.get("results")
            if not isinstance(results,list): raise ValueError("Invalid results envelope")
            received+=len(results)
            for r in results:
                if not isinstance(r,dict): continue
                job=normalize(source,r,rejects)
                if job: rows[job["key"]]=job
        except (subprocess.SubprocessError,ValueError,OSError,TypeError) as exc:
            failures.append(source_failure(exc))
            # On a blocked/failed source stop; do not repeatedly hit it.
            break
    state="Partial" if failures and attempted>1 else "Unavailable" if failures else "Checked"
    return list(rows.values()), {"state":state,"count":len(rows),"returned":received,"queries":attempted,"rejections":dict(rejects),"detail":("Found no results for bounded keyword scan" if not received else "Bounded keyword scan; no completeness guarantee") if not failures else failures[0]+"; manual link remains available"}
def run_scan():
    previous={}
    if OUT.exists():
        try:
            for x in json.loads(OUT.read_text()).get("jobs",[]):
                portal=x.get("origin","").removesuffix(" search") in SOURCES
                if normalize(x.get("origin",""),dict(x,url=x.get("apply_url"),date=x.get("posted_on")),portal=portal):
                    previous[x["key"]]=x
        except (ValueError,KeyError): pass
    coverage={}; current=[]
    prior_links=set()
    for file in (OUT, ROOT/"data/jobs.json", ROOT/"data/collector-jobs.json", ROOT/"data/verified-jobs.json"):
        if not file.exists(): continue
        try:
            original=json.loads(file.read_text(encoding="utf-8"))
            for entry in original.get("jobs",[])+original.get("portal_jobs",[]):
                identity=canonical_identity(entry.get("apply_url"))
                if identity: prior_links.add(identity)
        except (OSError,ValueError,TypeError,AttributeError): pass
    # Preserve previously working official public feeds alongside the new portal sources.
    # These are the Career Radar board mappings, not a claim of all employer coverage.
    employers=[("lever","aeratechnology","Aera Technology"),("lever","mindtickle","Mindtickle"),("lever","safe","Safe Security"),("lever","100ms","100ms"),("greenhouse","lynxanalytics","Lynx Analytics"),("ashby","uptimeai","UptimeAI"),("ashby","sarvam","Sarvam AI"),("ashby","bolna","Bolna AI"),("ashby","sycamore","Sycamore"),("ashby","trailhq","Trail"),("ashby","handshake","Handshake"),("lever","brillio-2","Brillio"),("greenhouse","rubrik","Rubrik"),("greenhouse","okta","Okta"),("greenhouse","databricks","Databricks")]
    def employer_scan(board):
        from update_jobs import collect, experience_text
        ats,slug,company=board
        rows=[]; raw_count=0; rejects=Counter()
        for r in collect({"ats":ats,"slug":slug,"company":company}):
            raw_count+=1
            row=normalize(ats.title()+" · "+company, {"title":r.get("title"),"company":company,"location":r.get("location"),"url":r.get("url"),"id":r.get("job_id") or r.get("platform_id"),"experience":experience_text(r.get("description","")),"description":r.get("description",""),"work_mode":r.get("work_mode"),"isRemote":r.get("isRemote"),"date":r.get("date")},rejects,portal=False)
            if row: rows.append(row)
        return rows,{"state":"Checked","count":len(rows),"returned":raw_count,"rejections":dict(rejects),"detail":"Official public employer board; bounded list"}
    def add_rows(rows):
        for row in rows:
            if row["key"] in previous: row["first_seen"]=previous[row["key"]]["first_seen"]
            previous[row["key"]]=row
            current.append(row)
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        futures={ex.submit(scan_source,name,slug):name for name,slug in SOURCES.items()}
        for f in cf.as_completed(futures):
            n=futures[f]
            try: rows,info=f.result()
            except Exception: rows,info=[],{"state":"Unavailable","count":0,"detail":"Connector failed"}
            coverage[n]=info
            info["new"]=sum(canonical_identity(row["apply_url"]) not in prior_links for row in rows)
            print(f"{n}: {info['state']} | returned={info.get('returned',0)} | eligible={len(rows)} | new={info['new']} | {info['detail']}",flush=True)
            add_rows(rows)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futures={ex.submit(employer_scan,b):b for b in employers}
        for f in cf.as_completed(futures):
            ats,slug,company=futures[f]; name=ats.title()+" · "+company
            try: rows,info=f.result()
            except Exception as exc: rows,info=[],{"state":"Unavailable","count":0,"detail":source_failure(exc)}
            coverage[name]=info
            info["new"]=sum(canonical_identity(row["apply_url"]) not in prior_links for row in rows)
            print(f"{name}: {info['state']} | returned={info.get('returned',0)} | eligible={len(rows)} | new={info['new']} | {info['detail']}",flush=True)
            add_rows(rows)
    for n in MANUAL: coverage[n]={"state":"Manual","count":0,"detail":"Public search or authenticated alerts; not crawled"}
    current_links={canonical_identity(row["apply_url"]) for row in current}
    current_links.discard("")
    for row in previous.values():
        if canonical_identity(row.get("apply_url")) not in current_links:
            row["scan_status"]="not re-observed"
            row["status"]="Not returned by latest scan; recheck vacancy before applying"
        else:
            row["scan_status"]="returned"
    result={"new_jobs":len(current_links-prior_links),"refreshed_jobs":len(current_links & prior_links),"updated_at":dt.datetime.now(dt.timezone.utc).isoformat(),"returned_jobs":len(current_links),"jobs":list(previous.values()),"coverage":coverage}
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(OUT)
    return result
if __name__=="__main__":
    result=run_scan()
    print(json.dumps({"sources":result["coverage"],"stored":len(result["jobs"]),"new_jobs":result["new_jobs"],"refreshed_jobs":result["refreshed_jobs"]},indent=2))
