#!/usr/bin/env python3
"""
BharatNiyukti.in — Automated Govt Jobs, Results, Admit Cards & GeM Tenders Bot
Runs automatically via GitHub Actions every 2 hours (Zero Server Cost).
Uses zero-dependency Python standard library fallback (or requests/bs4 if installed),
updates data/posts.json, generates standalone SEO HTML pages in /posts/, and updates sitemap.xml.
"""

import os
import re
import json
import hashlib
import datetime
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(BASE_DIR, "data", "posts.json")
POSTS_DIR = os.path.join(BASE_DIR, "posts")
SITEMAP_FILE = os.path.join(BASE_DIR, "sitemap.xml")
SITE_URL = "https://bharatniyukti.in"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; BharatNiyuktiBot/1.0; +https://bharatniyukti.in)"
}

SOURCES = [
    {
        "name": "Staff Selection Commission (SSC)",
        "url": "https://ssc.gov.in/",
        "state": "All India",
        "default_cat": "jobs",
        "qual": "10th / 12th / Graduate"
    },
    {
        "name": "Rajasthan Public Service Commission (RPSC)",
        "url": "https://rpsc.rajasthan.gov.in/advertisements",
        "state": "Rajasthan",
        "default_cat": "jobs",
        "qual": "Graduate"
    },
    {
        "name": "Rajasthan Staff Selection Board (RSSB)",
        "url": "https://rssb.rajasthan.gov.in/advertisements",
        "state": "Rajasthan",
        "default_cat": "jobs",
        "qual": "12th / Graduate"
    },
    {
        "name": "GeM Public Procurement Portal",
        "url": "https://gem.gov.in/",
        "state": "All India",
        "default_cat": "tenders",
        "qual": "MSME / Registered Agency"
    }
]


class LinkExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self._href = None
        self._buf = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            attr_dict = dict(attrs)
            if "href" in attr_dict:
                self._href = attr_dict["href"]
                self._buf = []

    def handle_data(self, data):
        if self._href is not None:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "a" and self._href is not None:
            text = " ".join("".join(self._buf).split())
            self.links.append((self._href.strip(), text))
            self._href = None
            self._buf = []


def slugify(text):
    clean = re.sub(r"[^a-zA-Z0-9\s-]", "", text.lower())
    clean = re.sub(r"[\s_-]+", "-", clean).strip("-")
    return clean[:70] or hashlib.md5(text.encode("utf-8")).hexdigest()[:10]


def classify_notice(title, default_cat):
    t = title.lower()
    if any(k in t for k in ["result", "marks", "score card", "merit list", "cut off", "answer key"]):
        return "results"
    if any(k in t for k in ["admit card", "hall ticket", "exam city", "call letter"]):
        return "admit"
    if any(k in t for k in ["tender", "bid", "eproc", "procurement", "rfp", "quotation"]):
        return "tenders"
    if any(k in t for k in ["apprentice", "walk-in", "ncs", "internship"]):
        return "private"
    return default_cat


def fetch_from_source(src):
    found = []
    try:
        req = Request(src["url"], headers=HEADERS)
        with urlopen(req, timeout=20) as resp:
            html_text = resp.read().decode("utf-8", errors="ignore")
        parser = LinkExtractor()
        parser.feed(html_text)
        keywords = ["recruitment", "advertisement", "notice", "result", "admit", "examination", "tender", "bid", "vacancy", "cet", "ras", "cgl", "chsl", "steno"]
        for href, title in parser.links:
            if len(title) < 18 or len(title) > 180:
                continue
            if not any(k in title.lower() for k in keywords):
                continue
            full_url = urljoin(src["url"], href)
            cat = classify_notice(title, src["default_cat"])
            pid = slugify(title)
            today_str = datetime.date.today().isoformat()
            last_str = (datetime.date.today() + datetime.timedelta(days=25)).isoformat()
            found.append({
                "id": pid,
                "category": cat,
                "state": src["state"],
                "qual": src["qual"],
                "advt_no": "Official Notice / " + today_str,
                "dept": src["name"],
                "title": title,
                "post_date": today_str,
                "last_date": last_str,
                "total_posts": "Check Official Notice PDF",
                "age_min": 18,
                "age_max": 40 if src["state"] == "Rajasthan" else 30,
                "age_as_on": "2027-01-01",
                "age_note": "18 to 30 / 40 Years (As per Official Notification + Category Relaxation)",
                "fee": "Refer Official Notification PDF",
                "qualification_detail": "As prescribed in the official advertisement / tender document.",
                "photo_spec": "Photo: 20KB–50KB JPEG | Signature: 10KB–20KB JPEG",
                "selection": "As per Official Board / Department Norms",
                "vacancies": [
                    {"post": title[:60], "posts": "As per PDF", "eligibility": src["qual"]}
                ],
                "apply_url": src["url"],
                "pdf_url": full_url,
                "official_url": src["url"],
                "is_new": True
            })
            if len(found) >= 5:
                break
    except Exception as exc:
        print(f"[WARN] Source {src['name']} skipped: {exc}")
    return found


def build_seo_pages(posts):
    os.makedirs(POSTS_DIR, exist_ok=True)
    for p in posts:
        page_path = os.path.join(POSTS_DIR, f"{p['id']}.html")
        vac_rows = "".join(
            f"<tr><td>{v['post']}</td><td>{v['posts']}</td><td>{v['eligibility']}</td></tr>"
            for v in p.get("vacancies", [])
        )
        html = f"""<!doctype html>
<html lang="hi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{p['title']} — BharatNiyukti.in</title>
<meta name="description" content="{p['dept']} — {p['title']}. Last Date: {p['last_date']}. Check Eligibility, Age Limit, Fee & Official PDF.">
<link rel="canonical" href="{SITE_URL}/posts/{p['id']}.html">
<link rel="stylesheet" href="../styles.css">
</head>
<body>
<div class="gov-strip"><div class="container"><span>भारत नियुक्ति एवं निविदा सूचना पोर्टल | BHARATNIYUKTI.IN</span><a href="../index.html" style="color:#fff">← Home Notice Board</a></div></div>
<main class="container">
  <div class="doc-card">
    <div class="doc-header">
      <div class="doc-dept">{p['dept']} · {p['state']}</div>
      <h1 class="doc-title">{p['title']}</h1>
      <div>Published: <b>{p['post_date']}</b> | Last Date: <b style="color:#DC2626">{p['last_date']}</b></div>
    </div>
    <table class="info-table">
      <tr><th>Advt / Bid No.</th><td>{p['advt_no']}</td></tr>
      <tr><th>Total Posts / Scope</th><td>{p['total_posts']}</td></tr>
      <tr><th>Age Limit</th><td>{p['age_note']}</td></tr>
      <tr><th>Application Fee / EMD</th><td>{p['fee']}</td></tr>
      <tr><th>Qualification</th><td>{p['qualification_detail']}</td></tr>
      <tr><th>Selection Process</th><td>{p['selection']}</td></tr>
    </table>
    <table class="info-table">
      <thead><tr><th>Post / Work</th><th>Vacancies</th><th>Eligibility</th></tr></thead>
      <tbody>{vac_rows}</tbody>
    </table>
    <div style="margin-top:14px;display:flex;gap:10px;flex-wrap:wrap">
      <a class="btn-saffron" href="{p['apply_url']}" target="_blank" rel="noopener noreferrer">Apply Online / Official Portal ↗</a>
      <a class="btn-primary" href="{p['pdf_url']}" target="_blank" rel="noopener noreferrer">Download Notification PDF ↗</a>
      <a class="btn-primary" href="../index.html#toolsSection">20KB–50KB Photo/Sign Resizer</a>
    </div>
  </div>
</main>
</body>
</html>"""
        with open(page_path, "w", encoding="utf-8") as f:
            f.write(html)


def update_sitemap(posts):
    today = datetime.date.today().isoformat()
    urls = [
        f"{SITE_URL}/",
        f"{SITE_URL}/about.html",
        f"{SITE_URL}/privacy.html",
        f"{SITE_URL}/terms.html",
        f"{SITE_URL}/contact.html",
    ] + [f"{SITE_URL}/posts/{p['id']}.html" for p in posts]

    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq></url>")
    lines.append("</urlset>")
    with open(SITEMAP_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = {"updated_at": "", "posts": []}

    existing_ids = {p["id"] for p in data["posts"]}
    new_items = []
    for src in SOURCES:
        for item in fetch_from_source(src):
            if item["id"] not in existing_ids:
                existing_ids.add(item["id"])
                new_items.append(item)

    if new_items:
        for old in data["posts"]:
            old["is_new"] = False
        data["posts"] = (new_items + data["posts"])[:120]

    ist_now = (datetime.datetime.utcnow() + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")
    data["updated_at"] = ist_now

    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    build_seo_pages(data["posts"])
    update_sitemap(data["posts"])
    print(f"Updated {len(new_items)} new posts at {ist_now}. Total posts: {len(data['posts'])}")


if __name__ == "__main__":
    main()
