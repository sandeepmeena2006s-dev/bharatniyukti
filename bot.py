import json
import os
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
NOW = datetime.now(IST)
TODAY_STR = NOW.strftime("%Y-%m-%d")
TIME_STR = NOW.strftime("%Y-%m-%d %H:%M IST")

FEEDS = [
    ("https://www.freejobalert.com/feed/", "All India Govt Recruitment"),
    ("https://www.sarkariresult.com/rss.xml", "Central & State Govt Portal"),
    ("https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3", "Press Information Bureau (Govt of India)")
]

def clean_text(raw):
    if not raw:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    return re.sub(r"\s+", " ", text).strip()

def slugify(text):
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.lower()).strip("-")
    return s[:75] or f"post-{int(NOW.timestamp())}"

def detect_category(title):
    t = title.lower()
    if any(k in t for k in ["result", "cut off", "cutoff", "merit list", "score card", "marks", "answer key"]):
        return "Results & Cut-Off"
    if any(k in t for k in ["admit card", "hall ticket", "call letter", "exam date", "exam city", "schedule"]):
        return "Admit Cards"
    if any(k in t for k in ["tender", "gem", "bid", "eproc", "nit ", "rfp", "procurement"]):
        return "Govt / GeM Tenders"
    if any(k in t for k in ["apprentice", "ncs", "iti ", "trainee"]):
        return "Apprentice & NCS Jobs"
    return "Latest Govt Jobs"

def detect_org(title):
    t = title.upper()
    for code, name in [
        ("SSC", "Staff Selection Commission (SSC)"),
        ("UPSC", "Union Public Service Commission (UPSC)"),
        ("RPSC", "Rajasthan Public Service Commission (RPSC)"),
        ("RSSB", "Rajasthan Staff Selection Board (RSSB)"),
        ("RSMSSB", "Rajasthan Staff Selection Board (RSSB)"),
        ("RRB", "Railway Recruitment Board (RRB)"),
        ("IBPS", "Institute of Banking Personnel Selection (IBPS)"),
        ("SBI", "State Bank of India (SBI)"),
        ("DRDO", "Defence Research & Development Organisation (DRDO)"),
        ("ISRO", "Indian Space Research Organisation (ISRO)"),
        ("GEM", "Government e-Marketplace (GeM)")
    ]:
        if code in t:
            return name
    return "Central / State Govt Department"

def fetch_live_posts():
    posts = []
    seen_titles = set()
    headers = {"User-Agent": "Mozilla/5.0 (compatible; BharatNiyuktiBot/1.0)"}

    for url, default_org in FEEDS:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as resp:
                xml_data = resp.read()
            root = ET.fromstring(xml_data)
            items = root.findall(".//item")[:20]

            for item in items:
                title = clean_text(item.findtext("title"))
                link = clean_text(item.findtext("link"))
                desc = clean_text(item.findtext("description"))
                if not title or len(title) < 12 or title.lower() in seen_titles:
                    continue
                seen_titles.add(title.lower())

                cat = detect_category(title)
                org = detect_org(title)
                if org == "Central / State Govt Department":
                    org = default_org

                posts.append({
                    "id": slugify(title),
                    "title": title,
                    "category": cat,
                    "organization": org,
                    "state": "Rajasthan" if any(x in title.lower() for x in ["rajasthan", "rpsc", "rssb", "jaipur"]) else "All India",
                    "advt_no": f"BN-{NOW.strftime('%Y%m')}-{len(posts)+101}",
                    "post_date": TODAY_STR,
                    "last_date": "Check Official Notice",
                    "vacancies": "As per Official Notification",
                    "qualification": "10th / 12th / Graduate / Diploma (Post-wise)",
                    "age_limit": "18–40 Years (Relaxation as per Govt Rules)",
                    "fee": "As per Official Notification",
                    "apply_url": link or "https://ncs.gov.in/",
                    "pdf_url": link or "https://ncs.gov.in/",
                    "official_site": link or "https://www.india.gov.in/",
                    "summary": desc[:260] if desc else f"Official update for {title}. Verify dates and instructions on the official portal.",
                    "is_new": True
                })
        except Exception as e:
            print(f"Feed skipped ({url}): {e}")

    return posts[:45]

def main():
    os.makedirs("data", exist_ok=True)
    posts = fetch_live_posts()

    if posts:
        payload = {
            "last_updated": TIME_STR,
            "total": len(posts),
            "posts": posts
        }
        with open("data/posts.json", "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    urls = ["https://bharatniyukti.pages.dev/"] + [
        f"https://bharatniyukti.pages.dev/#post={p['id']}" for p in posts
    ]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    for u in urls:
        sitemap += f"  <url><loc>{u}</loc><lastmod>{TODAY_STR}</lastmod></url>\n"
    sitemap += "</urlset>\n"
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write(sitemap)

    print(f"Updated {len(posts)} live posts at {TIME_STR}")

if __name__ == "__main__":
    main()
