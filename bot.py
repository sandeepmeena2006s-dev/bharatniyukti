import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import re

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%d %b %Y")
sync_time = now_ist.strftime("%Y-%m-%d %H:%M IST")

FEEDS = [
    ("Latest Govt Jobs", "All India (Central)", "https://www.freejobalert.com/feed/"),
    ("Latest Govt Jobs", "Rajasthan", "https://www.freejobalert.com/rajasthan-government-jobs/feed/"),
    ("Results & Cut-Off", "All India (Central)", "https://www.freejobalert.com/exam-results/feed/"),
    ("Admit Cards", "All India (Central)", "https://www.freejobalert.com/admit-card/feed/"),
]

def clean_html(raw_html):
    cleanr = re.compile('<.*?>')
    return re.sub(cleanr, '', raw_html or '').strip()

def fetch_rss(url, default_cat, default_state, limit=15):
    items = []
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        for item in root.findall('.//item')[:limit]:
            title = clean_html(item.findtext('title'))
            link = (item.findtext('link') or '').strip()
            pub_date = (item.findtext('pubDate') or today_str)[:16]
            if not title or not link:
                continue
            
            t_lower = title.lower()
            cat = default_cat
            if any(k in t_lower for k in ['result', 'merit list', 'score card', 'answer key', 'cut off']):
                cat = "Results & Cut-Off"
            elif any(k in t_lower for k in ['admit card', 'hall ticket', 'call letter', 'exam date', 'city intimation']):
                cat = "Admit Cards"
            elif any(k in t_lower for k in ['apprentice', 'iti ', 'ncs']):
                cat = "Apprentice & NCS Jobs"
            elif any(k in t_lower for k in ['tender', 'nit ', 'bid', 'eprocurement', 'gem']):
                cat = "Govt / GeM Tenders"

            state = "Rajasthan" if any(k in t_lower for k in ['rajasthan', 'rpsc', 'rssb', 'jaipur', 'jodhpur', 'reet']) else default_state
            org = title.split('Recruitment')[0].split('Result')[0].split('Admit Card')[0].strip()[:45] or "Official Authority"

            items.append({
                "date": today_str,
                "category": cat,
                "state": state,
                "title": title,
                "org": org,
                "last_date": "Check Notification",
                "link": link
            })
    except Exception as e:
        print(f"Feed error {url}: {e}")
    return items

posts = []
seen_titles = set()

for cat, state, url in FEEDS:
    for p in fetch_rss(url, cat, state, limit=18):
        if p["title"] not in seen_titles:
            seen_titles.add(p["title"])
            posts.append(p)

# Verified Live Government Portals & Active Tenders / Apprentice / Admit Card Links (Always Populated)
guaranteed_entries = [
    {
        "date": today_str,
        "category": "Admit Cards",
        "state": "All India (Central)",
        "title": "SSC OTR & Combined Examination Admit Card / Application Status 2026",
        "org": "Staff Selection Commission (SSC)",
        "last_date": "Active Now",
        "link": "https://ssc.gov.in/"
    },
    {
        "date": today_str,
        "category": "Admit Cards",
        "state": "Rajasthan",
        "title": "RSSB / RSMSSB Rajasthan Exam Admit Card & SSO Hall Ticket Portal 2026",
        "org": "Rajasthan Staff Selection Board",
        "last_date": "Active Now",
        "link": "https://rssb.rajasthan.gov.in/admit-card"
    },
    {
        "date": today_str,
        "category": "Admit Cards",
        "state": "Rajasthan",
        "title": "RPSC Admit Card & Exam City Intimation Download Portal 2026",
        "org": "Rajasthan Public Service Commission",
        "last_date": "Active Now",
        "link": "https://rpsc.rajasthan.gov.in/admitcard"
    },
    {
        "date": today_str,
        "category": "Admit Cards",
        "state": "All India (Central)",
        "title": "RRB Railway Recruitment CEN Exam City Slip & E-Call Letter 2026",
        "org": "Railway Recruitment Board (RRB)",
        "last_date": "Active Now",
        "link": "https://www.rrbcdg.gov.in/"
    },
    {
        "date": today_str,
        "category": "Results & Cut-Off",
        "state": "All India (Central)",
        "title": "UPSC Civil Services / NDA / CDS / Engineering Final Result & Marks 2026",
        "org": "Union Public Service Commission",
        "last_date": "Released",
        "link": "https://upsc.gov.in/exams-related-info/final-result"
    },
    {
        "date": today_str,
        "category": "Results & Cut-Off",
        "state": "Rajasthan",
        "title": "RSSB Rajasthan Exam Final Result, Merit List & Cut-Off Marks 2026",
        "org": "RSSB Jaipur",
        "last_date": "Released",
        "link": "https://rssb.rajasthan.gov.in/results"
    },
    {
        "date": today_str,
        "category": "Govt / GeM Tenders",
        "state": "All India (Central)",
        "title": "Central Public Procurement Portal (CPPP) Active e-Tenders & NIT Notices",
        "org": "Govt of India (eProcure)",
        "last_date": "Daily Live Bids",
        "link": "https://eprocure.gov.in/eprocure/app"
    },
    {
        "date": today_str,
        "category": "Govt / GeM Tenders",
        "state": "All India (Central)",
        "title": "GeM (Government e-Marketplace) Active Govt Bids, RA & Tender Portal",
        "org": "Ministry of Commerce & Industry",
        "last_date": "Daily Live Bids",
        "link": "https://bidplus.gem.gov.in/all-bids"
    },
    {
        "date": today_str,
        "category": "Govt / GeM Tenders",
        "state": "Rajasthan",
        "title": "Rajasthan State e-Procurement Portal (eProc Rajasthan) Active NIT & Tenders",
        "org": "Govt of Rajasthan",
        "last_date": "Daily Live Bids",
        "link": "https://eproc.rajasthan.gov.in/nicgep/app"
    },
    {
        "date": today_str,
        "category": "Apprentice & NCS Jobs",
        "state": "All India (Central)",
        "title": "NAPS National Apprenticeship Promotion Scheme (ITI / Diploma / Graduate) 2026",
        "org": "Ministry of Skill Development (MSDE)",
        "last_date": "Open All Year",
        "link": "https://www.apprenticeshipindia.gov.in/apprenticeship/opportunity"
    },
    {
        "date": today_str,
        "category": "Apprentice & NCS Jobs",
        "state": "All India (Central)",
        "title": "National Career Service (NCS) Govt & PSU Verified Job Vacancies 2026",
        "org": "Ministry of Labour & Employment",
        "last_date": "Active Now",
        "link": "https://www.ncs.gov.in/"
    },
    {
        "date": today_str,
        "category": "Apprentice & NCS Jobs",
        "state": "All India (Central)",
        "title": "RRC Railway Act Apprentice Engagement (10th + ITI) Official Portal 2026",
        "org": "Indian Railways (RRC)",
        "last_date": "Check Zone",
        "link": "https://www.rrcactapprentice.in/"
    }
]

for g in guaranteed_entries:
    if g["title"] not in seen_titles:
        posts.append(g)

output = {
    "last_updated": sync_time,
    "total_posts": len(posts),
    "posts": posts
}

with open("data/posts.json", "w", encoding="utf-8") as f:
    json.dump(output, f, ensure_ascii=False, indent=2)

# Generate Sitemap
sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
sitemap.append(f'  <url><loc>https://bharatniyukti.pages.dev/</loc><lastmod>{now_ist.strftime("%Y-%m-%d")}</lastmod><priority>1.0</priority></url>')
sitemap.append('</urlset>')
with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write("\n".join(sitemap))

print(f"Successfully updated {len(posts)} posts across all 5 categories!")
