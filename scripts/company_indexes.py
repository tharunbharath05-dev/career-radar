"""Build per-company snapshots from public India job links and job page metadata."""
import html
import json
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote, urlsplit

from update_jobs import TARGET, locations, experience_text

HOSTS = {
    "Wipro": "careers.wipro.com",
    "Capgemini": "careers.capgemini.com",
    "Deloitte": "southasiacareers.deloitte.com",
    "EY": "careers.ey.com",
}
IST = timezone(timedelta(hours=5, minutes=30))
CITY = re.compile(r"^(Bangalore|Bengaluru|Hyderabad|Chennai|Coimbatore)[ -]+", re.I)


def read(url):
    req = urllib.request.Request(url, headers={"User-Agent":"CareerRadar/1.0 (public careers index)"})
    with urllib.request.urlopen(req, timeout=10) as response:
        if urlsplit(response.geturl()).hostname != urlsplit(url).hostname:
            raise ValueError("Unexpected host")
        return response.read(18_000_000)


def index_rows(xml, host):
    rows = {}
    for elem in ET.fromstring(xml).iterfind(".//{*}loc"):
        url = (elem.text or "").strip()
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.netloc != host or parts.query or parts.fragment:
            continue
        m = re.fullmatch(r"/(?:ey/)?job/([^/]+)/(\d+)/?",parts.path)
        if not m:
            continue
        slug = unquote(m[1])
        city = CITY.match(slug)
        if not city:
            continue
        title = re.sub(r"-(?:IND|KA|TN|TG|TS|IN)?-?\d{5,6}$", "", slug[city.end():], flags=re.I)
        title = " ".join(title.replace("-"," ").split())
        if TARGET.search(title):
            rows[m[2]] = dict(title=title, location=city[1], job_id=m[2], apply_url=url,
                              origin="Official job index", experience="See official posting")
    return list(rows.values())


def enrich(row, page):
    if 'itemtype="http://schema.org/JobPosting"' not in page and 'itemtype="https://schema.org/JobPosting"' not in page:
        return
    title = re.search(r'itemprop="title"[^>]*>([^<]+)',page)
    if title:
        row["title"] = " ".join(html.unescape(title[1]).split())
    location = re.findall(r'itemprop="(?:addressLocality|streetAddress)"\s+content="([^"]+)"',page)
    if location:
        row["location"] = " · ".join(dict.fromkeys(map(html.unescape,location)))
    body = page.partition('itemprop="description"')[2].split('class="apply')[0]
    text = " ".join(html.unescape(re.sub("<[^>]+>", " ", body)).split())
    row["experience"] = experience_text(text)
    row["origin"] = "Official job page"


def snapshot(name, host, dest):
    now = datetime.now(IST)
    start = time.monotonic()
    try:
        rows = index_rows(read("https://"+host+"/sitemap.xml"),host)
        if not rows:
            raise ValueError("No matching index links")
        rows.sort(key=lambda j: int(j["job_id"]),reverse=True)
        # Keep each build bounded. Other matching links stay available.
        for row in rows[:10]:
            if time.monotonic()-start > 32:
                break
            try:
                enrich(row,read(row["apply_url"]).decode("utf-8","replace"))
            except Exception as exc:
                if getattr(exc,"code",0) in (403,429):
                    break
                if getattr(exc,"code",0) in (404,410):
                    row["apply_url"] = ""
            time.sleep(.5)
        result = dict(company=name,asof=now.strftime("%Y-%m-%d %H:%M"),
                      rows=[r for r in rows if r["apply_url"] and locations(r["location"])])
        (dest/(name.lower()+".json")).write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
        print("Company index",name,len(result["rows"]))
    except Exception as exc:
        print("Company index unavailable",name,type(exc).__name__)


def package(dest):
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda item:snapshot(*item,dest),HOSTS.items()))

