"""Index Accenture India job postings using its public sitemap and JobPosting markup."""
import datetime as dt
import html
import json
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data/accenture.json"
BASE = "https://www.accenture.com/in-en/"
MAP = BASE + "jobpostings-sitemap.xml"
DETAIL = BASE + "careers/jobdetails?id="
ID = re.compile(r"[A-Za-z0-9_-]{3,90}")
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "CareerRadar/1.0 (public job index)"})
    with urllib.request.urlopen(req, timeout=12) as response:
        return response.read()


def ids(xml):
    found = {}
    for loc in ET.fromstring(xml).iterfind(".//{*}loc"):
        url = (loc.text or "").strip()
        key = url[len(DETAIL):-3]
        if url.startswith(DETAIL) and url.endswith("_en") and ID.fullmatch(key):
            found[key] = None
    if not found:
        raise ValueError("No India postings in sitemap")
    return list(found)


def plain(s):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", str(s or ""))).split())


def parse(page, key, today):
    for block in re.findall(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', page, re.I | re.S):
        try:
            j = json.loads(block)
        except ValueError:
            continue
        if not isinstance(j, dict) or j.get("@type") != "JobPosting":
            continue
        if str((j.get("identifier") or {}).get("value","")).casefold() != key.casefold():
            continue
        if (j.get("validThrough") or "9999")[:10] < today:
            return None
        places = j.get("jobLocation") or []
        if isinstance(places,dict):
            places = [places]
        cities = [plain((p.get("address") or {}).get("addressLocality")) for p in places]
        location = ", ".join(dict.fromkeys(c for c in cities if c and c.lower() != "unavailable"))
        band = re.search(r'Experience:\s*([\d.]+(?:\s*[-–]\s*[\d.]+|\+)?\s*(?:years?|months?))\b', page, re.I)
        exp = band[1] if band else ""
        req = j.get("experienceRequirements")
        if not exp and isinstance(req, dict):
            months = str(req.get("monthsOfExperience",""))
            if re.fullmatch(r"\d+(?:-\d+)?", months):
                exp = "–".join(f"{int(v)/12:g}" for v in months.split("-")) + " years"
        title = plain(j.get("title"))
        if title:
            desc = plain(j.get("description"))
            skills = re.search(r"(?:must have skills?|primary skills?)\s*:\s*(.{1,150}?)(?=\.|good to have|minimum|$)",desc,re.I)
            return dict(title=title, location=location or "India", experience=exp or "Not specified in available text",
                        type=plain(j.get("employmentType")), summary=skills[1].strip() if skills else "",
                        posted=(j.get("datePosted") or "")[:10], checked=today)
    raise ValueError("JobPosting unavailable")


def refresh(limit=100, seconds=240):
    start = time.monotonic()
    keys = ids(fetch(MAP))
    now = dt.datetime.now(IST)
    today = now.date().isoformat()
    old = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    current = set(keys)
    rows = {k:v for k,v in old.get("details",{}).items() if k in current}
    cursor = old.get("cursor",0) % len(keys)
    # Rotate through the index and give new arrivals and known matching IDs priority.
    known = [j.get("job_id") for j in json.loads((ROOT/"data/jobs.json").read_text())["jobs"]
             if j.get("company") == "Accenture"]
    recent = [k for k in reversed(keys) if k not in rows][:limit//4]
    stale = sorted((k for k,v in rows.items() if v["checked"] < (now.date()-dt.timedelta(days=2)).isoformat()),key=lambda k: rows[k]["checked"])
    todo = [k for k in known if k in current and k not in rows]+stale[:limit//8]+recent
    misses = 0
    attempts = 0
    seen = set()
    for n,k in enumerate(todo+keys[cursor:]+keys[:cursor]):
        if attempts >= limit or time.monotonic()-start >= seconds:
            break
        if n >= len(todo):
            cursor = (cursor+1) % len(keys)
        if k in seen or (n >= len(todo) and k in rows):
            continue
        seen.add(k)
        attempts += 1
        try:
            row = parse(fetch(DETAIL+k+"_en").decode("utf-8"), k, today)
            if row:
                rows[k] = row
            else:
                rows.pop(k,None)
            misses = 0
        except Exception as exc:
            misses += 1
            if isinstance(exc,urllib.error.HTTPError) and exc.code in (404,410):
                rows.pop(k,None)
            if getattr(exc,"code",0) in (403,429) or misses >= 5:
                print("Stopping detail refresh:", type(exc).__name__,getattr(exc,"code",""))
                break
        time.sleep(0.6)
    print("Accenture India",len(keys),"indexed",len(rows),"details",attempts,"attempts")
    CACHE.write_text(json.dumps(dict(asof=now.strftime("%Y-%m-%d %H:%M"),cursor=cursor,details=rows),
                                ensure_ascii=False,indent=1)+"\n")


def package(out):
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {}
    details = cache.get("details",{})
    try:
        keys = ids(fetch(MAP))
        stamp = dt.datetime.now(IST).strftime("%Y-%m-%d %H:%M")
    except Exception as exc:
        print("Accenture index unavailable",type(exc).__name__)
        keys, stamp = [], ""
    if keys:
        details = {k:details[k] for k in keys if k in details}
    out.write_text(json.dumps(dict(ids=keys,asof=stamp,details=details,checked=cache.get("asof","")),ensure_ascii=False))


if __name__ == "__main__":
    refresh()
