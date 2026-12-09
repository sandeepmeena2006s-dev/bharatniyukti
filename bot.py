import os
import json
import re
import hashlib
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%d %b %Y")
iso_date = now_ist.strftime("%Y-%m-%d")
sync_time = now_ist.strftime("%Y-%m-%d %H:%M IST")

API_KEYS = [
    os.environ.get("GEMINI_API_KEY", "").strip(),
    os.environ.get("GEMINI_API_KEY_2", "").strip()
]
API_KEYS = [k for k in API_KEYS if k]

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
    return re.sub(r'<.*?>', '', raw or '').strip()

def make_slug(title):
    s = re.sub(r'[^a-zA-Z0-9\s-]', '', title.lower())
    s = re.sub(r'[\s_-]+', '-', s).strip('-')[:55]
    h = hashlib.md5(title.encode()).hexdigest()[:5]
    return f"{s}-{h}.html"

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
        return "https://indianrailways.gov.in/"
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
        if "agle hourly update mein" in content or "https://www.rrbcdg.gov.in/" in content or len(content) < 2200:
            return True
    except Exception:
        return True
    return False

def call_gemini_with_fallback(prompt):
    for idx, key in enumerate(API_KEYS):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"]
        except Exception as e:
            print(f"Key #{idx+1} error, trying next:", e)
    return None

def generate_smart_article(title, org, category, state):
    if "Tender" in category:
        focus = """Write a clear, practical guide in Hinglish/Hindi for contractors, MSMEs, and suppliers about this tender/procurement topic.
        Cover: 1. Tender / Bid Overview, 2. Eligibility & Required Documents (GST, PAN, Turnover, MSME/Udyam), 3. EMD & Bid Submission Process on GeM/CPPP, 4. Important Compliance Tips."""
    elif "Educational" in category:
        focus = """Write a high-value educational & competitive exam article in clean Hinglish/Hindi for students.
        Cover: 1. Topic / Exam Importance, 2. Detailed Syllabus / Key Concepts / Notes (with bullet points or table), 3. Previous Trends / Expected Safe Score (if exam-related, label projections clearly), 4. Smart Revision & Exam Hall Tips."""
    elif "Admit Card" in category:
        focus = """Write a crisp, helpful update in Hinglish/Hindi for candidates appearing in this exam.
        Cover: 1. Exam & Admit Card Update, 2. Step-by-Step Hall Ticket Download Process, 3. Details to Verify on Admit Card, 4. Mandatory Exam-Day Documents & Guidelines."""
    elif "Results" in category:
        focus = """Write a clear update in Hinglish/Hindi about this Result / Answer Key / Cut-Off.
        Cover: 1. Result / Merit List Overview, 2. How to Check Score Card / Roll Number Online, 3. Cut-Off Factors & Normalization Rules, 4. Next Stage (DV / Skill Test / Mains) Preparation."""
    else:
        focus = """Write a complete, original recruitment & educational post in Hinglish/Hindi for Indian aspirants.
        Cover: 1. Recruitment / Notification Overview, 2. Educational Qualification & Age Limit (mention standard OBC 3 yr / SC-ST 5 yr relaxation; advise checking official PDF), 3. Selection Process & Syllabus Highlights, 4. Step-by-Step Online Application Process."""

    prompt = f"""You are a senior editor for BharatNiyukti.in (India's Govt Jobs, Education, Competitive Exams & Tenders portal).
{focus}

Details:
Title: {title}
Authority/Department: {org}
Category: {category}
State/Region: {state}

Formatting Rules:
- Do NOT repeat the main H1 title at the very top; start directly with an engaging intro <p> and <h2> section headings.
- Output ONLY clean HTML tags (<h2>, <h3>, <p>, <ul>, <li>, <table>, <tr>, <th>, <td>, <strong>). Do NOT include <html>, <head>, or <body> tags.
- Do NOT invent fake exact fee numbers, fake post counts, or fake dates; write 'Check Official Notification' where exact figures vary.
- Make every article detailed (400-600 words), useful, and 100% original."""

    text = call_gemini_with_fallback(prompt)
    if text:
        return re.sub(r'^```html\s*|\s*```$', '', text.strip())

    return f"""
    <p><strong>{org}</strong> ke antargat <strong>{category}</strong> ({state}) se judi mahatvapurna jaankari yahan di gayi hai. Sabhi yogy ummeedwar aur aavedak niche diye gaye nirdeshon ko dhyan se padhein aur official portal par jaakar prakriya poori karein.</p>
    <h2>Key Highlights & Eligibility Overview</h2>
    <ul>
      <li><strong>Conducting Authority / Board:</strong> {org}</li>
      <li><strong>Category & Region:</strong> {category} — {state}</li>
      <li><strong>Age Relaxation & Reservation:</strong> Sarkari niyamon ke anusaar OBC (3 varsh), SC/ST (5 varsh) aur PwBD ummeedwaron ko aayu seema mein chhoot lagu hoti hai.</li>
      <li><strong>Important Advice:</strong> Aavedan ya bid submit karne se pehle official notification PDF mein pad-wise yogyata aur aakhiri tareekh zaroor check karein.</li>
    </ul>
    <h2>Step-by-Step Online Process</h2>
    <ul>
      <li>Niche diye gaye <strong>Visit Official Portal</strong> button par click karke board ki adhikarik website kholein.</li>
      <li>Latest Notification / Recruitment / Tender section mein jaakar sambandhit link chunein.</li>
      <li>Apni details bharein, zaroori documents upload karein aur confirmation page ka print-out surakshit rakhein.</li>
    </ul>
    """

def build_html_page(post, body_html, official_url):
    return f"""<!DOCTYPE html>
<html lang="hi">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{post['title']} | BharatNiyukti.in</title>
  <meta name="description" content="{post['title']} — {post['org']} ({post['category']}) complete guide aur official portal link." />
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
</head>
<body>
  <header><a href="../index.html">← BharatNiyukti.in</a></header>
  <div class="wrap">
    <a class="back-link" href="../index.html">← Back to All Updates</a>
    <div class="badges">
      <span class="b1">{post['category']}</span>
      <span class="b2">{post['state']}</span>
      <span>📅 Updated: {post['date']}</span>
    </div>
    <h1>{post['title']}</h1>
    <p><strong>Authority / Source:</strong> {post['org']}</p>
    <hr style="border:none; border-top:1px solid #e2e8f0; margin:14px 0;" />
    {body_html}
    <div class="cta-box">
      <strong>Direct Official Government / Exam Portal</strong><br/>
      <a class="btn-gov" href="{official_url}" target="_blank" rel="noopener">Visit Official Portal →</a>
    </div>
  </div>
</body>
</html>"""

final_posts = []
seen = set()
ai_calls = 0

# 1. Diverse Guides First (Tenders, Study Notes, Scholarships, Cut-Offs, Apprentice)
for dg in DIVERSE_GUIDES:
    title = dg["title"]
    if title in seen:
        continue
    seen.add(title)
    slug = make_slug(title)
    page_path = f"posts/{slug}"
    official_url = get_official_portal(title, dg["cat"])
    post_obj = {
        "date": today_str,
        "category": dg["cat"],
        "state": dg["state"],
        "title": title,
        "org": dg["org"],
        "last_date": "Complete Guide",
        "link": page_path,
        "official_link": official_url
    }
    if needs_generation(page_path):
        if ai_calls < 15:
            html_body = generate_smart_article(title, dg["org"], dg["cat"], dg["state"])
            ai_calls += 1
        else:
            html_body = f"<p><strong>{dg['org']}</strong> ke is vishay par poori jaankari agle hourly update mein AI dwara publish hogi.</p>"
        with open(page_path, "w", encoding="utf-8") as pf:
            pf.write(build_html_page(post_obj, html_body, official_url))
    final_posts.append(post_obj)

# 2. Live RSS Feeds (Jobs, Rajasthan, Results, Admit Cards, Education News)
for cat, state, url in FEEDS:
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=15) as resp:
            root = ET.fromstring(resp.read())
        for item in root.findall('.//item')[:6]:
            title = clean_html(item.findtext('title'))
            if not title or title in seen:
                continue
            seen.add(title)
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
            slug = make_slug(title)
            page_path = f"posts/{slug}"
            official_url = get_official_portal(title, c)

            post_obj = {
                "date": today_str,
                "category": c,
                "state": st,
                "title": title,
                "org": org,
                "last_date": "Active / Check Details",
                "link": page_path,
                "official_link": official_url
            }

            if needs_generation(page_path):
                if ai_calls < 15:
                    html_body = generate_smart_article(title, org, c, st)
                    ai_calls += 1
                else:
                    html_body = f"<p><strong>{org}</strong> dwara jaari {c} update ka poora vivaran agle hourly update mein AI dwara publish hoga.</p>"
                with open(page_path, "w", encoding="utf-8") as pf:
                    pf.write(build_html_page(post_obj, html_body, official_url))

            final_posts.append(post_obj)
    except Exception as e:
        print("Feed skip:", e)

with open("data/posts.json", "w", encoding="utf-8") as f:
    json.dump({"last_updated": sync_time, "total_posts": len(final_posts), "posts": final_posts}, f, ensure_ascii=False, indent=2)

sitemap = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
sitemap.append(f'  <url><loc>https://bharatniyukti.pages.dev/</loc><lastmod>{iso_date}</lastmod><priority>1.0</priority></url>')
for p in final_posts:
    sitemap.append(f'  <url><loc>https://bharatniyukti.pages.dev/{p["link"]}</loc><lastmod>{iso_date}</lastmod><priority>0.85</priority></url>')
sitemap.append('</urlset>')
with open("sitemap.xml", "w", encoding="utf-8") as f:
    f.write("\n".join(sitemap))

print(f"Published {len(final_posts)} pages ({ai_calls} fresh/upgraded AI articles generated).")
