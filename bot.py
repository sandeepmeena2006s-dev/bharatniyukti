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
        return ("agle hourly update mein" in txt or "1. Official Overview</h2>" in txt or len(txt) < 5500)
    except Exception:
        return True

def call_ai(prompt):
    ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    for gk in GROQ_KEYS:
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=json.dumps({
                "model": "llama-3.3-70b-versatile",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.55,
                "max_tokens": 2800
            }).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {gk}", "User-Agent": ua}
        )
        try:
            with urllib.request.urlopen(req, timeout=35) as r:
                time.sleep(2)
                return json.loads(r.read().decode())["choices"][0]["message"]["content"]
        except Exception as e:
            print("Groq err:", e)
    for k in GEMINI_KEYS:
        for m in ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]:
            req = urllib.request.Request(
                f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={k}",
                data=json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode(),
                headers={"Content-Type": "application/json", "User-Agent": ua}
            )
            try:
                with urllib.request.urlopen(req, timeout=35) as r:
                    time.sleep(3)
                    return json.loads(r.read().decode())["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                print("Gemini err:", e)
    return None

def deep_fallback(title, org, cat, state):
    st, so, sc, ss = html.escape(title), html.escape(org), html.escape(cat), html.escape(state)
    if "Tender" in cat:
        return f"""<p><strong>{so}</strong> aur Government e-Marketplace (GeM) / Central Public Procurement Portal (CPPP) par <strong>{st}</strong> ({ss}) se judi poori jaankari is guide mein di gayi hai. Agar aap ek MSME, Startup, OEM ya registered contractor hain, to is lekh ko padhne ke baad aapko bidding ya registration ke liye kisi aur website par jaane ki zaroorat nahi padegi.</p>
<h2>1. Quick Overview & Tender Summary Table</h2>
<table><tr><th>Parameter</th><th>Complete Information</th></tr><tr><td>Procuring Authority</td><td>{so} ({ss})</td></tr><tr><td>Portal Platform</td><td>Government e-Marketplace (GeM) / eProcure CPPP</td></tr><tr><td>Eligible Bidders</td><td>OEMs, Authorized Resellers, MSMEs, Startups & Class-A/B/C Contractors</td></tr><tr><td>Bidding System</td><td>Two-Packet Online Bidding (Technical Evaluation + Financial BOQ)</td></tr><tr><td>EMD & Turnover Rule</td><td>Udyam MSME & DPIIT Startup units ke liye EMD chhoot lagu (NIT check karein)</td></tr></table>
<h2>2. Eligibility Criteria & Seller Registration Rules</h2>
<ul><li><strong>Legal Entity:</strong> Bidder ke paas valid Proprietorship, Partnership Firm, LLP ya Private Limited registration hona chahiye.</li><li><strong>Tax Compliance:</strong> Active GST Registration Certificate aur PAN Card business ke naam par hona anivarya hai.</li><li><strong>Past Performance:</strong> Sarkari vibhagon mein pichhle 3 varshon ke work order / CRAC (Consignee Receipt & Acceptance Certificate) technical evaluation mein kaam aate hain.</li></ul>
<h2>3. Zaroori Documents Ki Complete Checklist</h2>
<ul><li>Active GSTIN Certificate aur PAN Card ki self-attested PDF copy.</li><li>Udyam Registration (MSME) / DPIIT Startup Certificate (EMD exemption ke liye).</li><li>Pichhle 3 financial years ka CA certified Audited Balance Sheet aur Turnover Certificate.</li><li>Class-3 Digital Signature Certificate (Signing + Encryption DSC) — CPPP / eProcure portals ke liye.</li><li>Cancelled Cheque aur Bank Mandate Form (payment settlement ke liye).</li></ul>
<h2>4. Step-by-Step Online Bid Submission Process</h2>
<ul><li><strong>Step 1 (Login):</strong> Niche diye gaye <em>Visit Official Portal</em> button se GeM / CPPP portal kholein aur Seller ID se login karein.</li><li><strong>Step 2 (Search & Download NIT):</strong> Bid Number ya Department naam search karke NIT aur ATC (Additional Terms & Conditions) PDF dhyan se padhein.</li><li><strong>Step 3 (Technical Bid Upload):</strong> Sabhi zaroori certificates ko clear PDF mein merge karke upload karein aur compliance sheet verify karein.</li><li><strong>Step 4 (Financial BOQ & Submit):</strong> Apna competitive rate quote bharein, OTP ya DSC se bid sign karein aur Acknowledgement Slip download karke surakshit rakhein.</li></ul>
<h2>5. Common Mistakes Jo Bid Reject Karwa Sakti Hain</h2>
<ul><li>Bina ATC (Additional Terms & Conditions) padhe bid submit karna ya expired GST/MSME certificate lagana.</li><li>Technical bid ke andar hi financial price disclose kar dena (isse bid turant disqualify ho jaati hai).</li></ul>
<h2>6. Frequently Asked Questions (FAQs)</h2>
<p><strong>Q1. Kya naye MSME ya Startup bina EMD jama kiye tender bhar sakte hain?</strong><br/>Haan, sarkari niyamon ke anusaar valid Udyam MSME aur DPIIT Startup registered firms ko Earnest Money Deposit (EMD) mein poori chhoot milti hai.</p>
<p><strong>Q2. GeM portal par seller registration ki koi fees lagti hai?</strong><br/>Nahi, GeM portal par seller account banana 100% free hai; kewal order milne par transaction charges lagu hote hain.</p>
<p><strong>Q3. Bid submit karne ke baad technical evaluation mein kitna samay lagta hai?</strong><br/>Aam taur par bid closing date ke 7 se 21 dino ke andar buyer department technical evaluation poora karke financial bid kholta hai.</p>"""
    return f"""<p><strong>{so}</strong> dwara <strong>{st}</strong> ({ss}) ke sambandh mein mahatvapurna adhikarik soochna jaari ki gayi hai. Is lekh mein humne eligibility, age limit, selection process, syllabus/pattern, zaroori documents aur online apply/check karne ki poori step-by-step prakriya vistar se samjhayi hai taaki aapko kisi aur source par jaane ki zaroorat na pade.</p>
<h2>1. Quick Overview & Key Highlights Table</h2>
<table><tr><th>Particulars</th><th>Complete Details</th></tr><tr><td>Conducting Authority</td><td>{so}</td></tr><tr><td>Post / Exam Category</td><td>{sc}</td></tr><tr><td>Job / Exam Region</td><td>{ss}</td></tr><tr><td>Application / Access Mode</td><td>100% Online via Official Portal</td></tr><tr><td>Age Relaxation Rules</td><td>OBC: 3 Years | SC/ST: 5 Years | PwBD: 10–15 Years (Govt Norms)</td></tr></table>
<h2>2. Educational Qualification & Age Limit Rules</h2>
<ul><li><strong>Educational Qualification:</strong> Pad ya pariksha ke anusaar manyata prapt board/university se 10th, 12th, ITI, Diploma ya Graduation degree anivarya hai (pad-wise vishesh yogyata ke liye official notification PDF dekhein).</li><li><strong>Age Limit & Relaxation:</strong> Aayu ki ganana official notification mein di gayi cut-off date ke aadhar par ki jaati hai. Arakshit vargon (SC, ST, OBC, EWS, Ex-Servicemen aur Divyang) ko sarkari niyamon ke anusaar upari aayu seema mein chhoot milti hai.</li></ul>
<h2>3. Selection Process & Exam Pattern Overview</h2>
<ul><li><strong>Stage 1 — Written Examination (CBT / OMR):</strong> Sabse pehle objective type pariksha aayojit ki jaati hai jisme General Intelligence & Reasoning, Quantitative Aptitude, General Awareness aur Language (Hindi/English) se sawal pooche jaate hain.</li><li><strong>Stage 2 — Skill Test / Physical Test (Jahan Lagu Ho):</strong> Stenography, Typing, Trade Test ya PET/PST qualifying nature ka hota hai.</li><li><strong>Stage 3 — Document Verification (DV) & Medical:</strong> Merit list mein aane wale abhyarthiyon ke mool dastavezon ki jaanch ke baad antim chayan hota hai.</li></ul>
<h2>4. Zaroori Documents Ki Complete Checklist</h2>
<ul><li>Aadhaar Card ya koi ek valid Government Photo ID Proof.</li><li>10th, 12th aur Higher Qualification ki Marksheets aur Certificates.</li><li>Latest Caste Certificate (OBC-NCL / SC / ST) aur EWS Certificate (agar lagu ho).</li><li>Domicile Certificate (Mool Niwas Praman Patra) — State level bhartiyon ke liye zaroori.</li><li>Haal hi ki passport size colour photograph aur saaf signature scan.</li></ul>
<h2>5. Step-by-Step Online Process (Apply / Admit Card / Result)</h2>
<ul><li><strong>Step 1:</strong> Niche diye gaye <em>Visit Official Portal</em> button par click karke {so} ki adhikarik website kholein.</li><li><strong>Step 2:</strong> Home page par One-Time Registration (OTR) ya Latest Notice / Recruitment / Result section par click karein.</li><li><strong>Step 3:</strong> Apna Registration Number, Date of Birth aur zaroori details savdhani se darj karein.</li><li><strong>Step 4:</strong> Form submit karne ya Admit Card / Score Card download karne ke baad uska PDF save karein aur 2 print-out nikal lein.</li></ul>
<h2>6. Frequently Asked Questions (FAQs)</h2>
<p><strong>Q1. Kya anya rajyon (Other States) ke ummeedwar bhi iske liye aavedan kar sakte hain?</strong><br/>Central Govt bhartiyon mein sabhi rajyon ke abhyarthi aavedan kar sakte hain; State Govt bhartiyon mein anya rajyon ke ummeedwaron ko General (UR) category ke antargat mana jaata hai.</p>
<p><strong>Q2. Online form bharne ke baad correction ka mauka milta hai kya?</strong><br/>Zyaadatar boards (jaise SSC, RPSC, RSSB) aavedan ki antim tithi ke baad 2 se 5 din ki Correction Window kholte hain, lekin OTR details pehle hi sahi bharein.</p>
<p><strong>Q3. Official notification aur direct portal link kahan milega?</strong><br/>Niche diye gaye hare rang ke <strong>Visit Official Portal</strong> button par click karke aap seedhe adhikarik website par pahunch sakte hain.</p>"""

def write_article(title, org, cat, state):
    prompt = f"""You are a senior editor at BharatNiyukti.in. Write an exhaustive, deeply detailed 900-1200 word HTML guide in clean, easy-to-read Hinglish/Hindi so that after reading this single article, the reader has ZERO remaining doubts and does not need to visit any other website.

Article Details:
- Title: {title}
- Authority / Board: {org}
- Category: {cat}
- Region: {state}

Mandatory 8-Section Structure (include ALL 8 sections with rich explanations):
1. Detailed Introduction (<p> explaining what this update/guide is, who it is for, and why it matters).
2. <h2>1. Quick Overview & Key Highlights Table</h2> (HTML <table> with 6-7 rows covering Authority, Category, Region, Mode, Selection/Bidding Type, Key Rules).
3. <h2>2. Eligibility Criteria, Qualification & Age / Registration Rules</h2> (Detailed breakdown with category-wise relaxation or MSME/Startup rules).
4. <h2>3. Selection Process / Exam Pattern / Bidding Stages</h2> (Step-by-step explanation + structured HTML <table> showing subjects/marks/stages or technical/financial bid stages).
5. <h2>4. Syllabus / Safe Score / Pay Scale & Cut-Off Analysis</h2> (Topic-wise breakdown and realistic preparation benchmarks; clearly label projections as expected trends).
6. <h2>5. Complete Documents Checklist</h2> (Detailed <ul> list of every document required).
7. <h2>6. Step-by-Step Online Process & Common Mistakes to Avoid</h2> (Clear numbered steps from portal visit to final printout + mistakes that cause rejection).
8. <h2>7. Frequently Asked Questions (FAQs)</h2> (6 realistic reader questions in <strong>Q1...</strong> followed by detailed practical answers).

Formatting Rules:
- Start directly with the intro <p> (do NOT repeat the H1 title).
- Output ONLY clean HTML tags (<h2>, <h3>, <p>, <ul>, <li>, <table>, <tr>, <th>, <td>, <strong>).
- Never invent fake exact fees or specific dates; write 'Check Official Notification' where exact figures vary."""

    res = call_ai(prompt)
    if res and len(res) > 1500:
        res = re.sub(r'^```html\s*|\s*```$', '', res.strip(), flags=re.I)
        return re.sub(r'</?(html|head|body|script|style)[^>]*>', '', res, flags=re.I).strip()
    return deep_fallback(title, org, cat, state)

def save_page(post, body_html, url):
    st, so, sc, ss = [html.escape(post[k], quote=True) for k in ('title', 'org', 'category', 'state')]
    page = f"""<!DOCTYPE html><html lang="hi"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>{st} | BharatNiyukti.in</title><meta name="description" content="{st} — {so} ({sc}) complete A-to-Z guide, eligibility, process, documents & FAQs."/><style>body{{font-family:system-ui,-apple-system,sans-serif;background:#f3f5f8;color:#1e293b;margin:0;line-height:1.72}}header{{background:#0f2942;color:#fff;padding:16px;border-bottom:4px solid #ff6b00}}header a{{color:#fbbf24;text-decoration:none;font-weight:700;font-size:20px}}.wrap{{max-width:880px;margin:18px auto;background:#fff;padding:24px;border-radius:12px;border:1px solid #dce3ec;box-shadow:0 2px 10px rgba(0,0,0,0.04)}}.badges{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:12px}}.b1{{background:#e0f2fe;color:#0369a1;padding:4px 10px;border-radius:5px;font-weight:700}}.b2{{background:#fef3c7;color:#92400e;padding:4px 10px;border-radius:5px;font-weight:600}}h1{{font-size:23px;color:#0f2942;margin:8px 0 14px;line-height:1.35}}h2{{font-size:18.5px;color:#0f2942;margin-top:24px;padding-bottom:6px;border-bottom:2px solid #e2e8f0}}h3{{font-size:16px;color:#1e3a5f;margin-top:16px}}p{{margin:10px 0}}ul{{padding-left:20px;margin:10px 0}}li{{margin-bottom:7px}}table{{width:100%;border-collapse:collapse;margin:14px 0}}th,td{{border:1px solid #cbd5e1;padding:10px;text-align:left;font-size:14px}}th{{background:#f1f5f9;color:#0f2942}}.cta-box{{background:#f0fdf4;border:1.5px solid #86efac;padding:18px;border-radius:10px;margin-top:26px;text-align:center}}.btn-gov{{display:inline-block;background:#138808;color:#fff;padding:12px 24px;border-radius:7px;text-decoration:none;font-weight:700;margin-top:10px}}.back-link{{display:inline-block;margin-bottom:12px;color:#0369a1;text-decoration:none;font-weight:600;font-size:14px}}</style><link rel="stylesheet" href="../theme.css"/></head><body><header><a href="../index.html">← BharatNiyukti.in</a></header><div class="wrap"><a class="back-link" href="../index.html">← Back to All Updates</a><div class="badges"><span class="b1">{sc}</span><span class="b2">{ss}</span><span>📅 Updated: {post['date']}</span></div><h1>{st}</h1><p><strong>Authority / Source:</strong> {so}</p><hr style="border:none;border-top:1px solid #e2e8f0;margin:14px 0"/>{body_html}<div class="cta-box"><strong>Direct Official Government / Exam Portal</strong><br/><a class="btn-gov" href="{url}" target="_blank" rel="noopener">Visit Official Portal →</a></div></div></body></html>"""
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
        body = write_article(title, org, cat, state) if ai_calls < 25 else deep_fallback(title, org, cat, state)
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
print(f"Done: {len(final_posts)} posts, {ai_calls} deep articles generated.")
# === END OF BOT.PY ===
