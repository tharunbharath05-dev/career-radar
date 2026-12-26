"""Bounded manual job discovery using vendored MIT India search adapters.
No LLM, credentials, personal data, login automation or remote feeds.
"""
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor/ai-job-search-india"
OUT = ROOT / "data/india-search.json"
CITIES = re.compile(r"\b(?:india|bengaluru|bangalore|chennai|hyderabad|coimbatore|pune|mumbai|navi mumbai|delhi|ncr|gurugram|gurgaon|noida|kolkata|ahmedabad|kochi|cochin|trivandrum|thiruvananthapuram|mysuru|mysore|indore|jaipur|chandigarh|bhubaneswar|vadodara|surat|nagpur|lucknow|visakhapatnam|vizag|vijayawada|mangalore|mangaluru|trichy|tiruchirappalli|madurai|goa|guwahati|patna|rajkot|ranchi|dehradun|kolhapur|salem|tirupati|tamil nadu|karnataka|telangana|maharashtra|kerala|gujarat|uttar pradesh)\b", re.I)
REMOTE = re.compile(r"\b(?:remote|work from home|wfh|work from anywhere)\b", re.I)
HYBRID = re.compile(r"\b(?:hybrid|on[- ]?site|on[- ]?premise|office[- ]based|work from office)\b", re.I)
ROLE = re.compile(r"\b(?:gen[ -]?ai|generative ai|agentic|llms?|rag|artificial intelligence|ai|machine learning|ml|data scientist|data science|data analyst|python|fastapi|langchain|langgraph|mcp)\b", re.I)
NONTECH = re.compile(r"\b(?:sales|recruiter|marketing|annotation|annotator|trainer|rater|labeling|labelling|writer|designer|legal|finance|auditor|human resources|data entry|business development|benefit verification)\b", re.I)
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
def experience_state(experience):
    s=compact(experience)
    vals=[float(x) / (12 if unit.lower().startswith("m") else 1) for x, unit in re.findall(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:[-–—]|to)?\s*(?:\d+(?:\.\d+)?\s*\+?\s*)?(years?|yrs?|months?|mos?)",s,re.I)]
    if vals: return "excluded" if max(vals)>3 else "stretch" if max(vals)>=2 else "match"
    return "match" if re.search(r"fresher|no experience|entry.level|graduate",s,re.I) else "review"
def normalize(source, r):
    title, company, location=(compact(r.get(k)) for k in ("title","company","location"))
    mode=compact(r.get("work_mode") or r.get("workplaceType"))
    if not title or not company or not CITIES.search(location) or not ROLE.search(title) or SENIOR.search(title) or NONTECH.search(title): return None
    if REMOTE.search(mode) or REMOTE.search(location): return None
    if re.search(r"\b(?:usa|united states|united kingdom|canada|australia|europe)\b",location,re.I) and not re.search(r"\bindia\b",location,re.I): return None
    url=safe_url(r.get("url"))
    if not url: return None
    exp=r.get("experience")
    if isinstance(exp,dict):
        exp=f'{exp.get("minValue")}–{exp.get("maxValue")} years' if exp.get("minValue") is not None and exp.get("maxValue") is not None else f'{exp["minValue"]}+ years' if exp.get("minValue") is not None else ""
    elif r.get("minExp") is not None:
        exp=f'{r["minExp"]}–{r["maxExp"]} years' if r.get("maxExp") is not None else f'{r["minExp"]}+ years'
    exp=compact(exp)
    if experience_state(exp)=="excluded": return None
    key="india:"+hashlib.sha256(url.encode()).hexdigest()[:20]
    skills=[compact(s,60) for s in (r.get("skills") or r.get("keywords") or r.get("tags") or []) if isinstance(s,str)][:20]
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
    rows={}; attempted=0; failures=[]; received=0
    for query in QUERIES:
        attempted+=1
        args=[node,str(VENDOR/slug/"cli.ts"),"search","--query",query,"--jobage","14","--limit","20","--format","json"]
        if slug=="freehire": args += ["--country","IN"]
        if slug=="iimjobs": args += ["--maxexp","3"]
        try:
            p=subprocess.run(args,capture_output=True,text=True,timeout=45,check=True,env=safe_env(),cwd=ROOT)
            results=json.loads(p.stdout).get("results",[])
            received+=len(results)
            for r in results:
                job=normalize(source,r)
                if job: rows[job["key"]]=job
        except (subprocess.SubprocessError,ValueError,OSError,TypeError) as exc:
            failures.append(type(exc).__name__)
            # On a blocked/failed source stop; do not repeatedly hit it.
            break
    state="Partial" if failures and attempted>1 else "Unavailable" if failures else "Checked"
    return list(rows.values()), {"state":state,"count":len(rows),"returned":received,"queries":attempted,"detail":"Limited keyword scan; no completeness guarantee" if not failures else "Source inaccessible or parser failed; manual link remains available"}
def run_scan():
    previous={}
    if OUT.exists():
        try: previous={x["key"]:x for x in json.loads(OUT.read_text()).get("jobs",[])}
        except (ValueError,KeyError): pass
    coverage={}; current=[]
    # Preserve previously working official public feeds alongside the new portal sources.
    # These are the Career Radar board mappings, not a claim of all employer coverage.
    employers=[("lever","aeratechnology","Aera Technology"),("lever","mindtickle","Mindtickle"),("lever","safe","Safe Security"),("lever","100ms","100ms"),("greenhouse","lynxanalytics","Lynx Analytics"),("ashby","uptimeai","UptimeAI"),("ashby","sarvam","Sarvam AI"),("ashby","bolna","Bolna AI"),("ashby","sycamore","Sycamore"),("ashby","trailhq","Trail"),("ashby","handshake","Handshake"),("lever","brillio-2","Brillio"),("greenhouse","rubrik","Rubrik"),("greenhouse","okta","Okta"),("greenhouse","databricks","Databricks")]
    def employer_scan(board):
        from update_jobs import collect, experience_text
        ats,slug,company=board
        rows=[]
        for r in collect({"ats":ats,"slug":slug,"company":company}):
            row=normalize(ats.title()+" · "+company, {"title":r.get("title"),"company":company,"location":r.get("location"),"url":r.get("url"),"id":r.get("job_id") or r.get("platform_id"),"experience":experience_text(r.get("description",""))})
            if row: rows.append(row)
        return rows,{"state":"Checked","count":len(rows),"detail":"Official public employer board; bounded list"}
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
            add_rows(rows)
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        futures={ex.submit(employer_scan,b):b for b in employers}
        for f in cf.as_completed(futures):
            ats,slug,company=futures[f]; name=ats.title()+" · "+company
            try: rows,info=f.result()
            except Exception: rows,info=[],{"state":"Unavailable","count":0,"detail":"Public employer board not accessible"}
            coverage[name]=info
            add_rows(rows)
    for n in MANUAL: coverage[n]={"state":"Manual","count":0,"detail":"Public search or authenticated alerts; not crawled"}
    result={"updated_at":dt.datetime.now(dt.timezone.utc).isoformat(),"returned_jobs":len(current),"jobs":list(previous.values()),"coverage":coverage}
    tmp=OUT.with_suffix(".tmp");tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8");tmp.replace(OUT)
    return result
if __name__=="__main__":
    result=run_scan()
    print(json.dumps({"sources":result["coverage"],"stored":len(result["jobs"])},indent=2))
