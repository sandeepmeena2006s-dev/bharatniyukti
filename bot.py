import os, json, re, time, html, hashlib, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
now_ist = datetime.now(IST)
today_str = now_ist.strftime("%d %b %Y")
iso_date = now_ist.strftime("%Y-%m-%d")
sync_time = now_ist.strftime("%Y-%m-%d %H:%M IST")

GROQ_KEYS = [k for k in [os.environ.get("GEMINI_API_KEY_3", "").strip(), os.environ.get("GEMINI_API_KEY_4", "").strip(), os.environ.get("GEMINI_API_KEY_5", "").strip()] if k]
GEMINI_KEYS = [k for k in [os.environ.get("GEMINI_API_KEY", "").strip(), os.environ.get("GEMINI_API_KEY_2", "").strip()] if k]

os.makedirs("posts", exist_ok=True)
os.makedirs("data", exist_ok=True)

FEEDS = [
    ("Latest Govt Jobs", "All India (Central)", "https://www.freejobalert.com/feed/"),
    ("Latest Govt Jobs", "Rajasthan", "https://www.freejobalert.com/rajasthan-government-jobs/feed/"),
    ("Results & Cut-Off", "All India (Central)", "https://www.freejobalert.com/exam-results/feed/"),
    ("Admit Cards", "All India (Central)", "https://www.freejobalert.com/admit-card/feed/"),
    ("Educational & Exam Guides", "All India (Central)", "https://www.jagranjosh.com/rss/josh/articles.xml")
]

GUIDES = [
    ("GeM Portal Par Government Tender Kaise Bharein — Complete Registration & Bidding Guide", "Govt / GeM Tenders", "All India (Central)", "Government e-Marketplace (GeM)"),
    ("SSC CGL 2027 Syllabus, Exam Pattern, Expected Seats & Safe Score Analysis", "Educational & Exam Guides", "All India (Central)", "Staff Selection Commission (SSC)"),
    ("SSC Stenographer Grade C & D Complete Shorthand Skill Test, Syllabus & Cut-Off Guide", "Educational & Exam Guides", "All India (Central)", "Staff Selection Commission (SSC)"),
    ("Indian Polity & Constitution Top 50 Most Repeated Questions for SSC, Railway & RPSC", "Educational & Exam Guides", "All India (Central)", "BharatNiyukti Study Desk"),
    ("RSSB Rajasthan CET (Graduation & 12th Level) Complete Syllabus, Safe Score & Exam Strategy", "Educational & Exam Guides", "Rajasthan", "Rajasthan Staff Selection Board (RSSB)"),
    ("CPPP & eProcure Tenders Mein EMD Exemption (MSME / Startup) Kaise Lein — Step-by-Step", "Govt / GeM Tenders", "All India (Central)", "Central Public Procurement Portal"),
    ("RRB NTPC & Group D General Science + Static GK High-Scoring Topics & Cut-Off Trend", "Educational & Exam Guides", "All India (Central)", "Railway Recruitment Board (RRB)"),
    ("RPSC RAS Prelims & Mains Complete Booklist, Syllabus & Rajasthan GK Preparation Plan", "Educational & Exam Guides", "Rajasthan", "Rajasthan Public Service Commission (RPSC)"),
    ("National Scholarship Portal (NSP) & Rajasthan Post-Matric Scholarship Eligibility & Documents", "Educational & Exam Guides", "Rajasthan", "Ministry of Education / SJE"),
    ("NAPS & Railway Act Apprentice 2026-27 Registration, Merit Calculation & Stipend Rules", "Apprentice & NCS Jobs", "All India (Central)", "MSDE / Indian Railways")
]

def clean_html(raw):
    return html.unescape(re.sub(r'<.*?>', '', raw or '')).strip()

def make_slug(title):
    s = re.sub(r'[\s_-]+', '-', re.sub(r'[^a-zA-Z0-9\s-]', '', title.lower())).strip('-')[:55]
    return f"{s}-{hashlib.md5(title.encode()).hexdigest()[:6]}.html"

def get_age_days(created_iso):
    try:
        return max(0, (now_ist - datetime.strptime(created_iso, "%Y-%m-%d").replace(tzinfo=IST)).days)
    except Exception:
        return 0

def get_portal(title, cat):
    t = title.lower()
    if any(k in t for k in ['rpsc', 'ras ']): return "https://rpsc.rajasthan.gov.in/"
    if any(k in t for k in ['rssb', 'rsmssb', 'reet', 'rajasthan', 'patwari']): return "https://rssb.rajasthan.gov.in/"
    if 'ssc' in t: return "https://ssc.gov.in/"
    if 'upsc' in t: return "https://upsc.gov.in/"
    if any(k in t for k in ['rrb', 'rrc', 'railway']): return "https://www.rrbcdg.gov.in/"
    if any(k in t for k in ['ibps', 'sbi', 'bank']): return "https://www.ibps.in/"
    if 'scholarship' in t or 'nsp' in t: return "https://scholarships.gov.in/"
    if 'gem' in t or 'tender' in cat.lower() or 'eprocure' in t: return "https://gem.gov.in/"
    if 'apprentice' in t or 'ncs' in t: return "https://www.apprenticeshipindia.gov.in/"
    return "https://www.ncs.gov.in/"

def needs_gen(path):
    if not os.path.exists(path): return True
    try:
        txt = open(path, "r", encoding="utf-8").read()
        return ("agle hourly update mein" in txt or "Key Highlights & Eligibility Overview" in txt or "1. Official Overview</h2><table><tr><th>Authority" in txt or len(txt) < 4200)
    except Exception:
        return True

def call_ai(prompt):
    browser_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    for gk in GROQ_KEYS:
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}], "temperature": 0.6, "max_tokens": 1800}).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {gk}", "User-Agent": browser_ua}
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(2)
                return json.loads(r.read().decode())["choices"][0]["message"]["content"]
        except Exception as e:
            print("Groq err:", e)
    for k in GEMINI_KEYS:
        for m in ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": browser_ua}
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    time.sleep(3)
                    return json.loads(r.read().decode())["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                print("Gemini err:", e)
    return None

def detailed_fallback(title, org, cat, state):
    st, so, sc, ss = html.escape(title), html.escape(org), html.escape(cat), html.escape(state)
    if "Tender" in cat:
        return f"""<p><strong>{so}</strong> aur Government e-Marketplace (GeM) / Central Public Procurement Portal (CPPP) par <strong>{st}</strong> ({ss}) ke antargat online bidding aur seller registration ki poori prakriya niche step-by-step samjhayi gayi hai.</p>
<h2>1. Tender & Procurement Summary Table</h2>
<table><tr><th>Parameter</th><th>Complete Details</th></tr><tr><td>Procuring Authority</td><td>{so} ({ss})</td></tr><tr><td>Portal Type</td><td>Government e-Marketplace (GeM) / eProcure CPPP</td></tr><tr><td>Eligible Bidders</td><td>OEMs, Authorized Resellers, MSMEs, Startups & Contractors</td></tr><tr><td>EMD & Fee Exemption</td><td>Udyam / MSME & DPIIT Startup registered firms ke liye EMD chhoot lagu</td></tr></table>
<h2>2. Bidding Ke Liye Zaroori Documents Checklist</h2>
<ul><li><strong>Entity Registration:</strong> Proprietorship, Partnership Deed, LLP ya Private Limited Company certificate.</li><li><strong>Tax & Financial Proof:</strong> Active GSTIN Certificate, PAN Card, Cancelled Cheque aur CA certified pichhle 3 saal ka ITR / Turnover statement.</li><li><strong>Udyam / MSME Certificate:</strong> Earnest Money Deposit (EMD) aur prior experience relaxation ke liye zaroori.</li><li><strong>Class-3 DSC Token:</strong> CPPP aur state e-tender portals par bid encrypt aur sign karne ke liye anivarya.</li></ul>
<h2>3. Step-by-Step Online Bid Kaise Submit Karein?</h2>
<ul><li>Niche diye gaye <strong>Visit Official Portal</strong> button par click karke Seller / Bidder account se login karein.</li><li>Bid Number ya Department naam se tender search karein aur NIT (Notice Inviting Tender) PDF download karke technical specifications milayein.</li><li>Technical bid documents PDF mein upload karein, financial BOQ rate bharein aur OTP / DSC se bid verify karke acknowledgement receipt save karein.</li></ul>"""
    return f"""<p><strong>{so}</strong> dwara <strong>{st}</strong> ({ss}) se judi mahatvapurna soochna jaari ki gayi hai. Jo abhyarthi is update, eligibility, selection process aur official portal link ki talash kar rahe hain, unke liye poori jaankari niche di gayi hai.</p>
<h2>1. Key Highlights & Official Overview</h2>
<table><tr><th>Particulars</th><th>Details</th></tr><tr><td>Conducting Authority</td><td>{so}</td></tr><tr><td>Category & Region</td><td>{sc} — {ss}</td></tr><tr><td>Application / Access Mode</td><td>Online via Official Portal</td></tr><tr><td>Age Relaxation Rules</td><td>OBC: 3 Years | SC/ST: 5 Years | PwBD: As per Govt Norms</td></tr></table>
<h2>2. Eligibility, Documents & Selection Process</h2>
<ul><li><strong>Educational Qualification:</strong> Sambandhit pad ya pariksha ke anusaar 10th, 12th, ITI, Diploma ya Graduation degree (pad-wise detail ke liye official notification PDF dekhein).</li><li><strong>Selection Stages:</strong> Written Examination (CBT/OMR), Skill Test / Physical Test (jahan lagu ho), aur Document Verification (DV).</li><li><strong>Required Documents:</strong> Aadhaar Card, Educational Marksheets, Caste/EWS Certificate, Recent Passport Photo aur Signature.</li></ul>
<h2>3. Step-by-Step Official Portal Process</h2>
<ul><li>Niche diye gaye <strong>Visit Official Portal</strong> button par click karke adhikarik website kholein.</li><li>Latest Notice / Recruitment / Admit Card / Result section mein jaakar apna registration number aur janm tithi darj karein.</li><li>Sabhi details check karke form submit karein ya admit card / result PDF download karke future reference ke liye print nikal lein.</li></ul>"""

def write_article(title, org, cat, state):
    prompt = f"""You are a senior editor at BharatNiyukti.in. Write a comprehensive, detailed 600-800 word HTML guide in clear Hinglish/Hindi for:
Title: {title} | Authority: {org} | Category: {cat} | Region: {state}
Rules:
- Start directly with an engaging intro <p> and <h2> sections (do NOT repeat the H1 title).
- Include at least one structured HTML <table> and detailed bulleted <ul> lists with practical steps, eligibility/documents, and tips.
- Tailor strictly to the category (Tender -> GeM/CPPP registration, bidding steps, EMD & MSME documents; Exam Guide -> syllabus, exam pattern, cut-off trends & preparation strategy; Job/Result/Admit Card -> eligibility, selection stages, documents & step-by-step portal process).
- Output ONLY clean HTML tags (<h2>, <h3>, <p>, <ul>, <li>, <table>, <tr>, <th>, <td>, <strong>). Never invent fake exact fees or dates."""
    res = call_ai(prompt)
    if res and len(res) > 700:
        res = re.sub(r'^```html\s*|\s*```$', '', res.strip(), flags=re.I)
        return re.sub(r'</?(html|head|body|script|style)[^>]*>', '', res, flags=re.I).strip()
    return detailed_fallback(title, org, cat, state)

def save_page(post, body_html, url):
    st, so, sc, ss = [html.escape(post[k], quote=True) for k in ('title', 'org', 'category', 'state')]
    page = f"""<!DOCTYPE html><html lang="hi"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>{st} | BharatNiyukti.in</title><meta name="description" content="{st} — {so} ({sc}) guide & official portal link."/><style>body{{font-family:system-ui,-apple-system,sans-serif;background:#f3f5f8;color:#1e293b;margin:0;line-height:1.65}}header{{background:#0f2942;color:#fff;padding:16px;border-bottom:4px solid #ff6b00}}header a{{color:#fbbf24;text-decoration:none;font-weight:700;font-size:20px}}.wrap{{max-width:860px;margin:18px auto;background:#fff;padding:20px;border-radius:10px;border:1px solid #dce3ec}}.badges{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:12px}}.b1{{background:#e0f2fe;color:#0369a1;padding:3px 9px;border-radius:4px;font-weight:700}}.b2{{background:#fef3c7;color:#92400e;padding:3px 9px;border-radius:4px;font-weight:600}}h1{{font-size:22px;color:#0f2942;margin:8px 0 14px}}h2,h3{{color:#0f2942;margin-top:18px}}table{{width:100%;border-collapse:collapse;margin:12px 0}}th,td{{border:1px solid #cbd5e1;padding:9px;text-align:left;font-size:14px}}th{{background:#f1f5f9}}.cta-box{{background:#f0fdf4;border:1px solid #86efac;padding:16px;border-radius:8px;margin-top:22px;text-align:center}}.btn-gov{{display:inline-block;background:#138808;color:#fff;padding:12px 22px;border-radius:6px;text-decoration:none;font-weight:700;margin-top:8px}}.back-link{{display:inline-block;margin-bottom:12px;color:#0369a1;text-decoration:none;font-weight:600;font-size:14px}}</style><link rel="stylesheet" href="../theme.css"/></head><body><header><a href="../index.html">← BharatNiyukti.in</a></header><div class="wrap"><a class="back-link" href="../index.html">← Back to All Updates</a><div class="badges"><span class="b1">{sc}</span><span class="b2">{ss}</span><span>📅 Updated: {post['date']}</span></div><h1>{st}</h1><p><strong>Authority / Source:</strong> {so}</p><hr style="border:none;border-top:1px solid #e2e8f0;margin:14px 0"/>{body_html}<div class="cta-box"><strong>Direct Official Government / Exam Portal</strong><br/><a class="btn-gov" href="{url}" target="_blank" rel="noopener">Visit Official Portal →</a></div></div></body></html>"""
    with open(post['link'], "w", encoding="utf-8") as f:
        f.write(page)

old_posts, old_dates = [], {}
if os.path.exists("data/posts.json"):
    try:
        old_posts = json.load(open("data/posts.json", "r", encoding="utf-8")).get("posts", [])
        old_dates = {p["link"]: p["created_at"] for p in old_posts if p.get("link") and p.get("created_at")}
    except Exception:
        pass

final_posts, seen, ai_calls = [], set(), 0

def add_post(title, org, cat, state, last_date):
    global ai_calls
    link = f"posts/{make_slug(title)}"
    if link in seen: return
    seen.add(link)
    url = get_portal(title, cat)
    obj = {"date": today_str, "created_at": old_dates.get(link, iso_date), "category": cat, "state": state, "title": title, "org": org, "last_date": last_date, "link": link, "official_link": url}
    if needs_gen(link):
        body = write_article(title, org, cat, state) if ai_calls < 20 else detailed_fallback(title, org, cat, state)
        ai_calls += 1
        save_page(obj, body, url)
    final_posts.append(obj)

for t, c, s, o in GUIDES:
    add_post(t, o, c, s, "Complete Guide")

for cat, state, url in FEEDS:
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        root = ET.fromstring(urllib.request.urlopen(req, timeout=15).read())
        for item in root.findall('.//item')[:6]:
            title = clean_html(item.findtext('title'))
            if not title: continue
            tl = title.lower()
            c = "Results & Cut-Off" if any(k in tl for k in ['result','merit list','score card','answer key','cut off']) else "Admit Cards" if any(k in tl for k in ['admit card','hall ticket','call letter','exam date']) else "Apprentice & NCS Jobs" if any(k in tl for k in ['apprentice','iti ','ncs']) else "Govt / GeM Tenders" if any(k in tl for k in ['tender','nit ','bid','gem']) else "Educational & Exam Guides" if any(k in tl for k in ['syllabus','preparation','study','scholarship','board','cbse','exam pattern']) else cat
            st = "Rajasthan" if any(k in tl for k in ['rajasthan','rpsc','rssb','jaipur','reet']) else state
            org = title.split('Recruitment')[0].split('Result')[0].split('Admit Card')[0].split(':')[0].strip()[:48] or "Official Authority"
            add_post(title, org, c, st, "Active / Check Details")
    except Exception as e:
        print("Feed skip:", e)

for op in old_posts:
    lk = op.get("link", "")
    if lk and lk not in seen and os.path.exists(lk) and get_age_days(op.get("created_at", iso_date)) <= 30:
        seen.add(lk)
        final_posts.append(op)

for fn in os.listdir("posts"):
    fp = os.path.join("posts", fn)
    if f"posts/{fn}" not in seen and os.path.isfile(fp):
        os.remove(fp)

json.dump({"last_updated": sync_time, "total_posts": len(final_posts), "posts": final_posts}, open("data/posts.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">', f'  <url><loc>https://bharatniyukti.pages.dev/</loc><lastmod>{iso_date}</lastmod><priority>1.0</priority></url>'] + [f'  <url><loc>https://bharatniyukti.pages.dev/{p["link"]}</loc><lastmod>{iso_date}</lastmod><priority>0.85</priority></url>' for p in final_posts] + ['</urlset>']
open("sitemap.xml", "w", encoding="utf-8").write("\n".join(sm))
print(f"Done: {len(final_posts)} posts, {ai_calls} AI articles.")
# === END OF BOT.PY ===
