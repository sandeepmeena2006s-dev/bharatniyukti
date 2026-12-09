import os
import json
import re
import time
import html
import hashlib
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%d %b %Y")
iso_date = now_ist.strftime("%Y-%m-%d")
sync_time = now_ist.strftime("%Y-%m-%d %H:%M IST")

API_KEYS = [k for k in [
    os.environ.get("GEMINI_API_KEY", "").strip(),
    os.environ.get("GEMINI_API_KEY_2", "").strip()
] if k]

MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]

os.makedirs("posts", exist_ok=True)
os.makedirs("data", exist_ok=True)

FEEDS = [
    ("Latest Govt Jobs", "All India (Central)", "https://www.freejobalert.com/feed/"),
    ("Latest Govt Jobs", "Rajasthan", "https://www.freejobalert.com/rajasthan-government-jobs/feed/"),
    ("Results & Cut-Off", "All India (Central)", "https://www.freejobalert.com/exam-results/feed/"),
    ("Admit Cards", "All India (Central)", "https://www.freejobalert.com/admit-card/feed/"),
    ("Educational & Exam Guides", "All India (Central)", "https://www.jagranjosh.com/rss/josh/articles.xml")
]

DIVERSE_GUIDES = [
    {"title": "GeM Portal Par Government Tender Kaise Bharein — Complete Registration & Bidding Guide", "cat": "Govt / GeM Tenders", "state": "All India (Central)", "org": "Government e-Marketplace (GeM)"},
    {"title": "SSC CGL 2027 Syllabus, Exam Pattern, Expected Seats & Safe Score Analysis", "cat": "Educational & Exam Guides", "state": "All India (Central)", "org": "Staff Selection Commission (SSC)"},
    {"title": "SSC Stenographer Grade C & D Complete Shorthand Skill Test, Syllabus & Cut-Off Guide", "cat": "Educational & Exam Guides", "state": "All India (Central)", "org": "Staff Selection Commission (SSC)"},
    {"title": "Indian Polity & Constitution Top 50 Most Repeated Questions for SSC, Railway & RPSC", "cat": "Educational & Exam Guides", "state": "All India (Central)", "org": "BharatNiyukti Study Desk"},
    {"title": "RSSB Rajasthan CET (Graduation & 12th Level) Complete Syllabus, Safe Score & Exam Strategy", "cat": "Educational & Exam Guides", "state": "Rajasthan", "org": "Rajasthan Staff Selection Board (RSSB)"},
    {"title": "CPPP & eProcure Tenders Mein EMD Exemption (MSME / Startup) Kaise Lein — Step-by-Step", "cat": "Govt / GeM Tenders", "state": "All India (Central)", "org": "Central Public Procurement Portal"},
    {"title": "RRB NTPC & Group D General Science + Static GK High-Scoring Topics & Cut-Off Trend", "cat": "Educational & Exam Guides", "state": "All India (Central)", "org": "Railway Recruitment Board (RRB)"},
    {"title": "RPSC RAS Prelims & Mains Complete Booklist, Syllabus & Rajasthan GK Preparation Plan", "cat": "Educational & Exam Guides", "state": "Rajasthan", "org": "Rajasthan Public Service Commission (RPSC)"},
    {"title": "National Scholarship Portal (NSP) & Rajasthan Post-Matric Scholarship Eligibility & Documents", "cat": "Educational & Exam Guides", "state": "Rajasthan", "org": "Ministry of Education / SJE"},
    {"title": "NAPS & Railway Act Apprentice 2026-27 Registration, Merit Calculation & Stipend Rules", "cat": "Apprentice & NCS Jobs", "state": "All India (Central)", "org": "MSDE / Indian Railways"}
]

def clean_html(raw):
    return html.unescape(re.sub(r'<.*?>', '', raw or '')).strip()

def make_slug(title):
    s = re.sub(r'[^a-zA-Z0-9\s-]', '', title.lower())
    s = re.sub(r'[\s_-]+', '-', s).strip('-')[:55]
    h = hashlib.md5(title.encode()).hexdigest()[:6]
    return f"{s}-{h}.html"

def get_age_days(created_iso):
    try:
        dt = datetime.strptime(created_iso, "%Y-%m-%d").replace(tzinfo=IST)
        return max(0, (now_ist - dt).days)
    except Exception:
        return 0

def get_official_portal(title, category):
    t = title.lower()
    if any(k in t for k in ['rpsc', 'ras ']):
        return "https://rpsc.rajasthan.gov.in/"
    if any(k in t for k in ['rssb', 'rsmssb', 'reet', 'rajasthan', 'patwari']):
        return "https://rssb.rajasthan.gov.in/"
    if 'ssc' in t:
        return "https://ssc.gov.in/"
    if 'upsc' in t:
        return "https://upsc.gov.in/"
    if any(k in t for k in ['rrb', 'rrc', 'railway']):
        return "https://www.rrbcdg.gov.in/"
    if any(k in t for k in ['ibps', 'sbi', 'bank']):
        return "https://www.ibps.in/"
    if 'scholarship' in t or 'nsp' in t:
        return "https://scholarships.gov.in/"
    if 'gem' in t or 'tender' in category.lower() or 'eprocure' in t:
        return "https://bidplus.gem.gov.in/all-bids"
    if 'apprentice' in t or 'ncs' in t:
        return "https://www.apprenticeshipindia.gov.in/"
    return "https://www.ncs.gov.in/"

def needs_generation(page_path):
    if not os.path.exists(page_path):
        return True
    try:
        with open(page_path, "r", encoding="utf-8") as f:
            content = f.read()
        if (
            "agle hourly update mein" in content
            or "Key Highlights & Eligibility Overview" in content
            or len(content) < 2600
        ):
            return True
    except Exception:
        return True
    return False

def call_gemini_resilient(prompt):
    for key in API_KEYS:
        for model in MODELS:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
            payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    time.sleep(4)
                    return text
            except Exception as e:
                print(f"Fallback ({model}):", e)
                time.sleep(1)
    return None

def sanitize_ai_html(raw_text):
    clean = re.sub(r'^```html\s*|\s*```$', '', raw_text.strip(), flags=re.IGNORECASE)
    clean = re.sub(r'</?(html|head|body|script|style)[^>]*>', '', clean, flags=re.IGNORECASE)
    return clean.strip()

def generate_smart_article(title, org, category, state):
    if "Tender" in category:
        focus = "Write a practical guide in Hinglish/Hindi for contractors & MSMEs covering: 1. Tender Overview, 2. Eligibility & Documents (GST, PAN, Udyam), 3. GeM/CPPP Bidding & EMD Rules, 4. Compliance Tips."
    elif "Educational" in category:
        focus = "Write an educational & exam guide in Hinglish/Hindi covering: 1. Topic Overview, 2. Detailed Syllabus / Study Notes / Key Facts, 3. Expected Safe Score / Trends (label projections clearly), 4. Preparation Tips."
    elif "Admit Card" in category:
        focus = "Write a crisp exam update in Hinglish/Hindi covering: 1. Exam & Hall Ticket Update, 2. Download Steps, 3. Details to Check, 4. Exam-Day Rules."
    elif "Results" in category:
        focus = "Write a clear result update in Hinglish/Hindi covering: 1. Result Overview, 2. Steps to Check Score Card, 3. Cut-Off & Normalization Factors, 4. Next Selection Stage."
    else:
        focus = "Write an original recruitment & career post in Hinglish/Hindi covering: 1. Notification Overview, 2. Qualification & Age Limit (OBC 3 yr / SC-ST 5 yr relaxation note), 3. Selection Process & Syllabus, 4. Step-by-Step Online Apply Process."

    prompt = f"""You are a senior editor for BharatNiyukti.in.
{focus}
Title: {title} | Authority: {org} | Category: {category} | State: {state}
Rules:
- Start directly with an intro <p> and <h2> sections (do NOT repeat the H1 title).
- Output ONLY clean HTML tags (<h2>, <h3>, <p>, <ul>, <li>, <table>, <tr>, <th>, <td>, <strong>).
- Never invent fake exact fees or dates; write 'Check Official Notification' where exact figures vary.
- Write 400-600 words, 100% original and helpful."""

    text = call_gemini_resilient(prompt)
    if text:
        return sanitize_ai_html(text)

    return f"""
    <p><strong>{html.escape(org)}</strong> ke antargat <strong>{html.escape(category)}</strong> ({html.escape(state)}) se judi mahatvapurna jaankari yahan di gayi hai.</p>
    <h2>Key Highlights & Eligibility Overview</h2>
    <ul>
      <li><strong>Conducting Authority:</strong> {html.escape(org)}</li>
      <li><strong>Category & Region:</strong> {html.escape(category)} — {html.escape(state)}</li>
      <li><strong>Age Relaxation:</strong> Sarkari niyamon ke anusaar OBC (3 varsh) aur SC/ST (5 varsh) ko aayu seema mein chhoot lagu hoti hai.</li>
    </ul>
    <h2>Step-by-Step Online Process</h2>
    <ul>
      <li>Niche diye gaye <strong>Visit Official Portal</strong> button par click karke adhikarik website kholein aur official notification check karein.</li>
    </ul>
    """

def build_html_page(post, body_html, official_url):
    safe_title = html.escape(post['title'], quote=True)
    safe_org = html.escape(post['org'], quote=True)
    safe_cat = html.escape(post['category'], quote=True)
    safe_state = html.escape(post['state'], quote=True)
    return f"""<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title} | BharatNiyukti.in</title>
  <meta name="description" content="{safe_title} — {safe_org} ({safe_cat}) complete guide aur official portal link." />
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #f3f5f8; color: #1e293b; margin: 0; line-height: 1.65; }}
    header {{ background: #0f2942; color: #fff; padding: 16px; border-bottom: 4px solid #ff6b00; }}
    header a {{ color: #fbbf24; text-decoration: none; font-weight: 700; font-size: 20px; }}
    .wrap {{ max-width: 860px; margin: 18px auto; background: #fff; padding: 20px; border-radius: 10px; border: 1px solid #dce3ec; }}
    .badges {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; font-size: 12px; }}
    .b1 {{ background: #e0f2fe; color: #0369a1; padding: 3px 9px; border-radius: 4px; font-weight: 700; }}
    .b2 {{ background: #fef3c7; color: #92400e; padding: 3px 9px; border-radius: 4px; font-weight: 600; }}
    h1 {{ font-size: 22px; color: #0f2942; margin: 8px 0 14px; }}
    h2, h3 {{ color: #0f2942; margin-top: 18px; }}
    table {{ width: 100%; border-collapse: collapse; margin: 12px 0; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 9px; text-align: left; font-size: 14px; }}
    th {{ background: #f1f5f9; }}
    .cta-box {{ background: #f0fdf4; border: 1px solid #86efac; padding: 16px; border-radius: 8px; margin-top: 22px; text-align: center; }}
    .btn-gov {{ display: inline-block; background: #138808; color: #fff; padding: 12px 22px; border-radius: 6px; text-decoration: none; font-weight: 700; margin-top: 8px; }}
    .back-link {{ display: inline-block; margin-bottom: 12px; color: #0369a1; text-decoration: none; font-weight: 600; font-size: 14px; }}
  </style>
  <link rel="stylesheet" href="../theme.css" />
</head>
<body>
  <header><a href="../index.html">← BharatNiyukti.in</a></header>
  <div class="wrap">
    <a class="back-link" href="../index.html">← Back to All Updates</a>
    <div class="badges">
      <span class="b1">{safe_cat}</span>
      <span class="b2">{safe_state}</span>
      <span>📅 Updated: {post['date']}</span>
    </div>
    <h1>{safe_title}</h1>
    <p><strong>Authority / Source:</strong> {safe_org}</p>
    <hr style="border:none; border-top:1px solid #e2e8f0; margin:14px 0;" />
    {body_html}
    <div class="cta-box">
      <strong>Direct Official Government / Exam Portal</strong><br/>
      <a class="btn-gov" href="{official_url}" target="_blank" rel="noopener">Visit Official Portal →</a>
    </div>
  </div>
</body>
</html>"""

existing_posts = []
old_dates = {}
if os.path.exists("data/posts.json"):
    try:
        with open("data/posts.json", "r", encoding="utf-8") as f:
            existing_posts = json.load(f).get("posts", [])
            for ep in existing_posts:
                if ep.get("link") and ep.get("created_at"):
                    old_dates[ep["link"]] = ep["created_at"]
    except Exception:
        existing_posts = []

final_posts = []
seen_links = set()
ai_calls = 0

# 1. Diverse Evergreen Guides (Always active)
for dg in DIVERSE_GUIDES:
    title = dg["title"]
    slug = make_slug(title)
    page_path = f"posts/{slug}"
    if page_path in seen_links:
        continue
    seen_links.add(page_path)
    official_url = get_official_portal(title, dg["cat"])
    created_at = old_dates.get(page_path, iso_date)
    post_obj = {
        "date": today_str,
        "created_at": created_at,
        "category": dg["cat"],
        "state": dg["state"],
        "title": title,
        "org": dg["org"],
        "last_date": "Complete Guide",
        "link": page_path,
        "official_link": official_url
    }
    if needs_generation(page_path):
        if ai_calls < 5:
            html_body = generate_smart_article(title, dg["org"], dg["cat"], dg["state"])
            ai_calls += 1
        else:
            html_body = f"<p><strong>{html.escape(dg['org'])}</strong> ke is vishay par poori jaankari agle hourly update mein AI dwara publish hogi.</p>"
        with open(page_path, "w", encoding="utf-8") as pf:
            pf.write(build_html_page(post_obj, html_body, official_url))
    final_posts.append(post_obj)

# 2. Live RSS Feeds
for cat, state, url in FEEDS:
    try:
        req = urllib.request.Request(url, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/rss+xml, application/xml, text/xml'
        })
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        for item in root.findall('.//item')[:6]:
            title = clean_html(item.findtext('title'))
            if not title:
                continue
            slug = make_slug(title)
            page_path = f"posts/{slug}"
            if page_path in seen_links:
                continue
            seen_links.add(page_path)

            t_low = title.lower()
            c = cat
            if any(k in t_low for k in ['result', 'merit list', 'score card', 'answer key', 'cut off']):
                c = "Results & Cut-Off"
            elif any(k in t_low for k in ['admit card', 'hall ticket', 'call letter', 'exam date']):
                c = "Admit Cards"
            elif any(k in t_low for k in ['apprentice', 'iti ', 'ncs']):
                c = "Apprentice & NCS Jobs"
            elif any(k in t_low for k in ['tender', 'nit ', 'bid', 'gem']):
                c = "Govt / GeM Tenders"
            elif any(k in t_low for k in ['syllabus', 'preparation', 'study', 'scholarship', 'board', 'cbse', 'exam pattern']):
                c = "Educational & Exam Guides"

            st = "Rajasthan" if any(k in t_low for k in ['rajasthan', 'rpsc', 'rssb', 'jaipur', 'reet']) else state
            org = title.split('Recruitment')[0].split('Result')[0].split('Admit Card')[0].split(':')[0].strip()[:48] or "Official Authority"
            official_url = get_official_portal(title, c)
            created_at = old_dates.get(page_path, iso_date)

            post_obj = {
                "date": today_str,
                "created_at": created_at,
                "category": c,
                "state": st,
                "title": title,
                "org": org,
                "last_date": "Active / Check Details",
                "link": page_path,
                "official_link": official_url
            }

            if needs_generation(page_path):
                if ai_calls < 5:
                    html_body = generate_smart_article(title, org, c, st)
                    ai_calls += 1
                else:
                    html_body = f"<p><strong>{html.escape(org)}</strong> dwara jaari {html.escape(c)} update ka poora vivaran agle hourly update mein AI dwara publish hoga.</p>"
                with open(page_path, "w", encoding="utf-8") as pf:
                    pf.write(build_html_page(post_obj, html_body, official_url))

            final_posts.append(post_obj)
    except Exception as e:
        print("Feed skip:", e)

# 3. Merge active posts from last 30 calendar days
for old_p in existing_posts:
    link = old_p.get("link", "")
    if link and link not in seen_links and os.path.exists(link):
        c_date = old_p.get("created_at", iso_date)
        if get_age_days(c_date) <= 30:
            old_p["created_at"] = c_date
            seen_links.add(link)
            final_posts.append(old_p)

# 4. Exact 30-Calendar-Day Cleanup
for fname in os.listdir("posts"):
    fpath = os.path.join("posts", fname)
    rel_path = f"posts/{fname}"
    if rel_path not in seen_links and os.path.isfile(fpath):
        os.remove(fpath)

with open("data/posts.json", "w", encoding="utf-8") as f:
    json.dump({"last_updated": sync_time, "total_posts": len(final_posts), "posts": final_posts}, f, ensure_ascii=False, indent=2)

sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
sitemap.append(f'  <url><loc>https://bharatniyukti.pages.dev/</loc><lastmod>{iso_date}</lastmod><priority>1.0</priority></url>')
for p in final_posts:
    sitemap.append(f'  <url><loc>https://bharatniyukti.pages.dev/{p["link"]}</loc><lastmod>{iso_date}</lastmod><priority>0.85</priority></url>')
sitemap.append('</urlset>')
with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write("\n".join(sitemap))

print(f"Published {len(final_posts)} active pages ({ai_calls} fresh AI articles generated).")
