const REPO_OWNER = "sandeepmeena2006s-dev";
  const REPO_NAME = "bharatniyukti";
  const BRANCH = "main";
  const PIN_RECORD_KEY = "bn_admin_pin_v1";
  const LOCKOUT_KEY = "bn_admin_lockout_v1";
  const SESSION_TOKEN_KEY = "bn_admin_session_token";
  const SESSION_EXPIRES_KEY = "bn_admin_session_expires";
  const MAX_FAILED_ATTEMPTS = 5;
  const LOCKOUT_DURATION_MS = 5 * 60 * 1000;
  const SESSION_DURATION_MS = 15 * 60 * 1000;

  let SESSION_TOKEN = "";
  let SESSION_TIMER = 0;
  let ALL_POSTS = [];
  let POSTS_SHA = "";
  let REVIEW_ITEMS = [];
  let REVIEW_SHA = "";

  document.addEventListener("click", event => {
    const control = event.target instanceof Element ? event.target.closest("[data-action], [data-tab]") : null;
    if (!control) return;
    if (control.dataset.tab) {
      switchTab(control.dataset.tab, control);
      return;
    }
    const index = Number(control.dataset.index);
    switch (control.dataset.action) {
      case "unlock": unlockAdmin(); break;
      case "reset-vault": resetVault(); break;
      case "refresh": loadDashboardData(); break;
      case "lock": lockAdmin(); break;
      case "publish": publishManualPost(); break;
      case "approve-review": approveReviewItem(index); break;
      case "dismiss-review": dismissReviewItem(index); break;
    }
  });
  document.getElementById("adminSearch").addEventListener("input", renderPostsList);

  function toBase64(bytes) {
    return btoa(String.fromCharCode(...bytes));
  }

  async function hashPin(pin, salt) {
    const pinBytes = new TextEncoder().encode(pin);
    const combined = new Uint8Array(salt.length + pinBytes.length);
    combined.set(salt);
    combined.set(pinBytes, salt.length);
    return toBase64(new Uint8Array(await crypto.subtle.digest("SHA-256", combined)));
  }

  function equalHashes(left, right) {
    if (left.length !== right.length) return false;
    let difference = 0;
    for (let index = 0; index < left.length; index++) {
      difference |= left.charCodeAt(index) ^ right.charCodeAt(index);
    }
    return difference === 0;
  }

  function readLockout() {
    const state = JSON.parse(localStorage.getItem(LOCKOUT_KEY) || '{"attempts":0,"until":0}');
    if (state.until && state.until <= Date.now()) {
      localStorage.removeItem(LOCKOUT_KEY);
      return { attempts: 0, until: 0 };
    }
    return state;
  }

  function recordFailedAttempt() {
    const state = readLockout();
    state.attempts = (state.attempts || 0) + 1;
    if (state.attempts >= MAX_FAILED_ATTEMPTS) state.until = Date.now() + LOCKOUT_DURATION_MS;
    localStorage.setItem(LOCKOUT_KEY, JSON.stringify(state));
    return state;
  }

  function clearSession() {
    clearTimeout(SESSION_TIMER);
    SESSION_TOKEN = "";
    sessionStorage.removeItem(SESSION_TOKEN_KEY);
    sessionStorage.removeItem(SESSION_EXPIRES_KEY);
  }

  window.addEventListener("DOMContentLoaded", async () => {
    if (localStorage.getItem(PIN_RECORD_KEY)) {
      document.getElementById("lockDesc").textContent = "Apna PIN aur GitHub token darj karein. Token is tab ke session mein hi rahega.";
    }
    const expiresAt = Number(sessionStorage.getItem(SESSION_EXPIRES_KEY) || 0);
    const token = sessionStorage.getItem(SESSION_TOKEN_KEY) || "";
    if (token && expiresAt > Date.now()) {
      SESSION_TOKEN = token;
      document.getElementById("lockScreen").style.display = "none";
      document.getElementById("appScreen").style.display = "block";
      SESSION_TIMER = setTimeout(lockAdmin, expiresAt - Date.now());
      await loadDashboardData();
    } else {
      clearSession();
    }
  });

  async function unlockAdmin() {
    const errEl = document.getElementById("lockError");
    errEl.textContent = "";
    const lockState = readLockout();
    if (lockState.until > Date.now()) {
      errEl.textContent = `Too many failed attempts. Try again in ${Math.ceil((lockState.until - Date.now()) / 60000)} minute(s).`;
      return;
    }
    const pin = document.getElementById("pinInput").value.trim();
    const token = document.getElementById("ghTokenInput").value.trim();
    if (pin.length < 8) {
      errEl.textContent = "Kam se kam 8 characters ka PIN darj karein.";
      return;
    }
    if (!token) {
      errEl.textContent = "GitHub token darj karna zaroori hai.";
      return;
    }

    try {
      const saved = localStorage.getItem(PIN_RECORD_KEY);
      if (saved) {
        const record = JSON.parse(saved);
        const suppliedHash = await hashPin(pin, Uint8Array.from(atob(record.salt), char => char.charCodeAt(0)));
        if (!equalHashes(suppliedHash, record.hash)) {
          const failed = recordFailedAttempt();
          throw new Error(failed.until > Date.now() ? "Too many failed attempts. Locked for 5 minutes." : "Incorrect PIN.");
        }
      }

      const res = await fetch(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}`, {
        headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json" }
      });
      if (!res.ok) {
        const failed = recordFailedAttempt();
        throw new Error(failed.until > Date.now() ? "Too many failed attempts. Locked for 5 minutes." : "Invalid GitHub token or repository access.");
      }

      if (!saved) {
        const salt = crypto.getRandomValues(new Uint8Array(16));
        localStorage.setItem(PIN_RECORD_KEY, JSON.stringify({ salt: toBase64(salt), hash: await hashPin(pin, salt) }));
        document.getElementById("lockDesc").textContent = "PIN verified. Agli baar PIN aur GitHub token dono chahiye honge.";
      }
      localStorage.removeItem(LOCKOUT_KEY);
      SESSION_TOKEN = token;
      sessionStorage.setItem(SESSION_TOKEN_KEY, token);
      const expiresAt = Date.now() + SESSION_DURATION_MS;
      sessionStorage.setItem(SESSION_EXPIRES_KEY, String(expiresAt));
      clearTimeout(SESSION_TIMER);
      SESSION_TIMER = setTimeout(lockAdmin, SESSION_DURATION_MS);
      document.getElementById("pinInput").value = "";
      document.getElementById("ghTokenInput").value = "";
      document.getElementById("lockScreen").style.display = "none";
      document.getElementById("appScreen").style.display = "block";
      await loadDashboardData();
    } catch (e) {
      errEl.textContent = "Unlock failed: " + e.message;
    }
  }

  function lockAdmin() {
    clearSession();
    document.getElementById("appScreen").style.display = "none";
    document.getElementById("lockScreen").style.display = "flex";
    document.getElementById("lockDesc").textContent = "Session expired or locked. Apna PIN aur GitHub token dobara darj karein.";
  }

  function resetVault() {
    if (confirm("Saved PIN verifier aur lockout state hatana chahte hain?")) {
      clearSession();
      localStorage.removeItem(PIN_RECORD_KEY);
      localStorage.removeItem(LOCKOUT_KEY);
      location.reload();
    }
  }

  function switchTab(id, btn) {
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById(id).classList.add("active");
    btn.classList.add("active");
  }

  function b64EncodeUnicode(str) {
    return btoa(unescape(encodeURIComponent(str)));
  }

  function b64DecodeUnicode(str) {
    return decodeURIComponent(escape(atob(str.replace(/\n/g, ""))));
  }

  async function ghGetFile(path) {
    path = safeGitHubPath(path);
    const res = await fetch(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/contents/${path}?ref=${BRANCH}&t=${Date.now()}`, {
      headers: { Authorization: `Bearer ${SESSION_TOKEN}`, Accept: "application/vnd.github+json" }
    });
    if (!res.ok) return null;
    const data = await res.json();
    return { sha: data.sha, text: b64DecodeUnicode(data.content) };
  }

  async function ghPutFile(path, content, message, sha = null) {
    path = safeGitHubPath(path);
    const body = { message, content: b64EncodeUnicode(content), branch: BRANCH };
    if (sha) body.sha = sha;
    const res = await fetch(`https://api.github.com/repos/${REPO_OWNER}/${REPO_NAME}/contents/${path}`, {
      method: "PUT",
      headers: {
        Authorization: `Bearer ${SESSION_TOKEN}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json"
      },
      body: JSON.stringify(body)
    });
    if (!res.ok) {
      const err = await res.text();
      throw new Error(err);
    }
    return await res.json();
  }

  async function loadDashboardData() {
    document.getElementById("lastSyncText").textContent = "Fetching latest GitHub state...";
    const postsFile = await ghGetFile("data/posts.json");
    if (postsFile) {
      POSTS_SHA = postsFile.sha;
      const parsed = JSON.parse(postsFile.text);
      ALL_POSTS = parsed.posts || [];
      document.getElementById("lastSyncText").textContent = `Last Bot Sync: ${parsed.last_updated || "Active"}`;
      document.getElementById("kpiTotalPosts").textContent = ALL_POSTS.length;
      document.getElementById("kpiVersion").textContent = parsed.content_version || "v3.2";
      const rajCount = ALL_POSTS.filter(p => (p.state || "").toLowerCase().includes("rajasthan")).length;
      document.getElementById("kpiRajCount").textContent = rajCount;
    }

    const revFile = await ghGetFile("data/review_queue.json");
    if (revFile) {
      REVIEW_SHA = revFile.sha;
      const parsedRev = JSON.parse(revFile.text);
      REVIEW_ITEMS = parsedRev.items || [];
    } else {
      REVIEW_ITEMS = [];
    }

    document.getElementById("kpiReviewCount").textContent = REVIEW_ITEMS.length;
    document.getElementById("tabRevBadge").textContent = REVIEW_ITEMS.length;
    renderReviewList();
    renderPostsList();
    renderCategoryBreakdown();
  }

  function esc(s) {
    return String(s || "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m]));
  }

  function safeExternalUrl(value) {
    try {
      const url = new URL(String(value || "").trim());
      return url.protocol === "https:" && !url.username && !url.password ? url.href : "";
    } catch (error) {
      return "";
    }
  }

  function safePostLink(value) {
    const link = String(value || "");
    return /^posts\/[A-Za-z0-9_-]+\.html$/.test(link) ? link : "";
  }

  function safeGitHubPath(value) {
    const path = String(value || "");
    if (/^(data\/(posts|review_queue)\.json|posts\/[A-Za-z0-9_-]+\.html)$/.test(path)) return path;
    throw new Error("Unsupported GitHub content path.");
  }

  function sanitizeArticleHtml(raw) {
    const parsed = new DOMParser().parseFromString(String(raw || ""), "text/html");
    const allowed = new Set(["p", "h2", "h3", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "strong", "em", "br", "a"]);
    const blocked = new Set(["script", "style", "iframe", "object", "embed", "form", "input", "textarea", "select", "button", "svg", "math"]);
    function clean(node) {
      if (node.nodeType === Node.TEXT_NODE) return esc(node.nodeValue);
      if (node.nodeType !== Node.ELEMENT_NODE) return "";
      const tag = node.tagName.toLowerCase();
      if (blocked.has(tag)) return "";
      const content = Array.from(node.childNodes, clean).join("");
      if (!allowed.has(tag)) return content;
      if (tag === "br") return "<br/>";
      if (tag === "a") {
        const href = safeExternalUrl(node.getAttribute("href"));
        return href ? `<a href="${esc(href)}" target="_blank" rel="noopener noreferrer nofollow">${content}</a>` : content;
      }
      return `<${tag}>${content}</${tag}>`;
    }
    return Array.from(parsed.body.childNodes, clean).join("");
  }

  function renderReviewList() {
    const wrap = document.getElementById("reviewList");
    if (!REVIEW_ITEMS.length) {
      wrap.innerHTML = `<p style="color:#16a34a; font-weight:700;">✅ Koi pending item nahi hai. Sab clear hai!</p>`;
      return;
    }
    wrap.innerHTML = REVIEW_ITEMS.map((item, idx) => {
      const p = item.post || {};
      return `<div class="item-card">
        <div style="flex:1; min-width:240px;">
          <div>
            <span class="badge badge-warn">REVIEW</span>
            <span class="badge">${esc(p.category)}</span>
            <span class="badge">${esc(p.state)}</span>
          </div>
          <h3>${esc(p.title)}</h3>
          <div class="meta">Authority: ${esc(p.org)} | Queued: ${esc(item.queued_at)}</div>
          <div class="meta" style="color:#b45309; margin-top:4px;">Reason: ${esc((item.reasons || []).join(", "))}</div>
          ${safeExternalUrl(p.source_url) ? `<div style="margin-top:5px;"><a href="${esc(safeExternalUrl(p.source_url))}" target="_blank" rel="noopener noreferrer" style="font-size:12.5px;">Check Source Link ↗</a></div>` : ""}
        </div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          <button class="btn btn-green btn-sm" data-action="approve-review" data-index="${idx}">✓ Approve &amp; Publish</button>
          <button class="btn btn-red" data-action="dismiss-review" data-index="${idx}">✕ Reject</button>
        </div>
      </div>`;
    }).join("");
  }

  function renderPostsList() {
    const q = (document.getElementById("adminSearch").value || "").toLowerCase();
    const filtered = ALL_POSTS.filter(p =>
      (p.title || "").toLowerCase().includes(q) ||
      (p.category || "").toLowerCase().includes(q) ||
      (p.state || "").toLowerCase().includes(q)
    );
    document.getElementById("postsCountLabel").textContent = filtered.length;
    const wrap = document.getElementById("livePostsList");
    wrap.innerHTML = filtered.slice(0, 60).map(p => `
      <div class="item-card">
        <div>
          <div>
            <span class="badge badge-ok">${esc(p.approval_status || "PASS")}</span>
            <span class="badge">${esc(p.category)}</span>
            <span class="badge">${esc(p.state)}</span>
          </div>
          <h3>${esc(p.title)}</h3>
          <div class="meta">📅 ${esc(p.date)} | Org: ${esc(p.org)} | File: <code>${esc(p.link)}</code></div>
        </div>
        <div>
          <a href="${esc(safePostLink(p.link) || "index.html")}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm" style="text-decoration:none;">View ↗</a>
        </div>
      </div>
    `).join("");
  }

  function renderCategoryBreakdown() {
    const counts = {};
    ALL_POSTS.forEach(p => { counts[p.category] = (counts[p.category] || 0) + 1; });
    const rows = Object.entries(counts).map(([k, v]) =>
      `<div style="display:flex; justify-content:space-between; padding:8px 12px; border-bottom:1px solid #e2e8f0; font-size:14px;">
        <strong>${esc(k)}</strong><span>${v} posts</span>
      </div>`
    ).join("");
    document.getElementById("catBreakdown").innerHTML = `<h3 style="margin-bottom:8px; color:var(--navy);">Category Distribution</h3><div style="border:1px solid #e2e8f0; border-radius:8px;">${rows}</div>`;
  }

  function buildPostHtml(post, englishContent, hinglishContent) {
    const safePortal = safeExternalUrl(post.official_link);
    if (!safePortal) throw new Error("Official portal URL must use HTTPS.");
    function cleanBody(content) {
      const source = String(content || "");
      const safe = source.includes("<")
        ? sanitizeArticleHtml(source)
        : source.split(/\n+/).filter(Boolean).map(line => `<p>${esc(line)}</p>`).join("\n");
      if (!safe.trim()) throw new Error("Article body contains no safe content.");
      return safe;
    }
    const safeEnglish = cleanBody(englishContent);
    const safeHinglish = cleanBody(hinglishContent);
    return `<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/><title>${esc(post.title)} | BharatNiyukti.in</title><style>body{font-family:system-ui,-apple-system,sans-serif;background:#f3f5f8;color:#1e293b;margin:0;line-height:1.72}header{position:sticky;top:0;z-index:5;background:#0f2942;color:#fff;padding:12px 16px;border-bottom:4px solid #ff6b00;display:flex;justify-content:space-between;align-items:center;gap:12px}header a{color:#fbbf24;text-decoration:none;font-weight:700;font-size:20px}.lang-switch{display:flex;gap:4px}.lang-switch button{background:transparent;color:#fff;border:1px solid #94a3b8;border-radius:6px;padding:7px 10px;cursor:pointer;font-weight:700}.lang-switch button[aria-pressed=true]{background:#fbbf24;color:#0f2942}.wrap{max-width:880px;margin:18px auto;background:#fff;padding:24px;border-radius:12px;border:1px solid #dce3ec}.badges{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:12px}.b1{background:#e0f2fe;color:#0369a1;padding:4px 10px;border-radius:5px;font-weight:700}.b2{background:#fef3c7;color:#92400e;padding:4px 10px;border-radius:5px;font-weight:600}.b3{background:#dcfce7;color:#166534;padding:4px 10px;border-radius:5px;font-weight:600}h1{font-size:23px;color:#0f2942;margin:8px 0 14px}h2{font-size:18.5px;color:#0f2942;margin-top:24px;border-bottom:2px solid #e2e8f0;padding-bottom:6px}.disclaimer{background:#fffbeb;border-left:4px solid #f59e0b;padding:10px 14px;font-size:13px;color:#78350f;margin-top:20px;border-radius:4px}.cta-box{background:#f0fdf4;border:1.5px solid #86efac;padding:18px;border-radius:10px;margin-top:22px;text-align:center}.btn-gov{display:inline-block;background:#138808;color:#fff;padding:12px 24px;border-radius:7px;text-decoration:none;font-weight:700;margin-top:10px}[hidden]{display:none!important}</style></head><body><header><a href="../index.html">← BharatNiyukti.in</a><nav class="lang-switch" aria-label="Article language"><button type="button" data-language="en" aria-pressed="true">English</button><button type="button" data-language="hi-Latn" aria-pressed="false">Hinglish</button></nav></header><div class="wrap"><div class="badges"><span class="b1">${esc(post.category)}</span><span class="b2">${esc(post.state)}</span><span class="b3">📅 ${esc(post.last_date)}</span><span>Updated: ${esc(post.date)}</span></div><h1>${esc(post.title)}</h1><p><strong>Authority / Source:</strong> ${esc(post.org)}</p><hr style="border:none;border-top:1px solid #e2e8f0;margin:14px 0"/><div id="articleEnglish" lang="en">${safeEnglish}</div><div id="articleHinglish" lang="hi-Latn" hidden>${safeHinglish}</div><div class="disclaimer"><strong>Official Verification Note:</strong> Sateek jankari ke liye adhikarik notification dekhein.</div><div class="cta-box"><strong>Visit Official Portal</strong><br/><a class="btn-gov" href="${esc(safePortal)}" target="_blank" rel="noopener noreferrer">Official Website →</a></div></div><script src="../language.js" defer></script></body></html>`;
  }

  async function publishManualPost() {
    const statusEl = document.getElementById("publishStatus");
    const title = document.getElementById("pTitle").value.trim();
    const org = document.getElementById("pOrg").value.trim();
    const category = document.getElementById("pCat").value;
    const state = document.getElementById("pState").value;
    const last_date = document.getElementById("pLastDate").value.trim() || "Check Official Notice";
    const official_link = document.getElementById("pOfficialUrl").value.trim();
    const bodyText = document.getElementById("pBody").value.trim();
    const hinglishBodyText = document.getElementById("pBodyHinglish").value.trim();

    if (!title || !org || !safeExternalUrl(official_link) || !bodyText || !hinglishBodyText) {
      statusEl.style.color = "#dc2626";
      statusEl.textContent = "English aur Hinglish article dono, sabhi zaroori fields, aur https:// official URL bharein.";
      return;
    }

    const btn = document.getElementById("publishBtn");
    btn.disabled = true;
    statusEl.style.color = "#0f2942";
    statusEl.textContent = "Publishing post to GitHub & updating posts.json...";

    try {
      const now = new Date();
      const iso = now.toISOString().slice(0, 10);
      const dateStr = now.toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
      const slug = "posts/" + title.toLowerCase().replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-").slice(0, 55) + "-" + Math.random().toString(36).slice(2, 7) + ".html";

      const postObj = {
        date: dateStr,
        created_at: iso,
        category,
        state,
        title,
        org,
        last_date,
        link: slug,
        official_link,
        portal_label: "Official Portal",
        content_version: "admin_manual_v1",
        seo_version: "seo_v4.0",
        approval_status: "PASS"
      };

      await ghPutFile(slug, buildPostHtml(postObj, bodyText, hinglishBodyText), `Admin publish: ${title}`);

      const freshPosts = await ghGetFile("data/posts.json");
      const currentData = freshPosts ? JSON.parse(freshPosts.text) : { posts: [] };
      const updatedPosts = [postObj, ...(currentData.posts || [])];
      currentData.posts = updatedPosts;
      currentData.total_posts = updatedPosts.length;
      currentData.last_updated = `${iso} Admin`;

      await ghPutFile("data/posts.json", JSON.stringify(currentData, null, 2), `Update posts.json via Admin`, freshPosts ? freshPosts.sha : POSTS_SHA);

      statusEl.style.color = "#16a34a";
      statusEl.textContent = "✅ Post live ho gayi! 30-45 second mein Cloudflare Pages par dikhne lagegi.";
      document.getElementById("pTitle").value = "";
      document.getElementById("pBody").value = "";
      document.getElementById("pBodyHinglish").value = "";
      await loadDashboardData();
    } catch (e) {
      statusEl.style.color = "#dc2626";
      statusEl.textContent = "Publish error: " + e.message;
    } finally {
      btn.disabled = false;
    }
  }

  async function approveReviewItem(idx) {
    const item = REVIEW_ITEMS[idx];
    if (!item || !item.post) return;
    const p = Object.assign({}, item.post, { approval_status: "PASS", content_version: "admin_approved_v1", seo_version: "seo_v4.0" });
    try {
      const existingFile = await ghGetFile(p.link);
      if (!existingFile) {
        const htmlContent = buildPostHtml(
          p,
          `<p>${esc(p.org)} has published information about <strong>${esc(p.title)}</strong> for ${esc(p.state)}. Verify dates and eligibility in the official notification.</p>`,
          `<p>${esc(p.org)} ne <strong>${esc(p.title)}</strong> (${esc(p.state)}) ke baare mein soochna di hai. Tareekh aur eligibility official notification mein verify karein.</p>`
        );
        await ghPutFile(p.link, htmlContent, `Approve & create ${p.link}`);
      }

      const freshPosts = await ghGetFile("data/posts.json");
      const pData = JSON.parse(freshPosts.text);
      pData.posts = [p, ...(pData.posts || []).filter(x => x.link !== p.link)];
      pData.total_posts = pData.posts.length;
      await ghPutFile("data/posts.json", JSON.stringify(pData, null, 2), `Approve post ${p.link}`, freshPosts.sha);

      await dismissReviewItem(idx, true);
      alert("✅ Post approve hokar live archive mein jud gayi!");
    } catch (e) {
      alert("Error: " + e.message);
    }
  }

  async function dismissReviewItem(idx, silent = false) {
    try {
      const freshRev = await ghGetFile("data/review_queue.json");
      if (!freshRev) return;
      const rData = JSON.parse(freshRev.text);
      rData.items = (rData.items || []).filter((_, i) => i !== idx);
      rData.pending_count = rData.items.length;
      await ghPutFile("data/review_queue.json", JSON.stringify(rData, null, 2), "Update review_queue.json via Admin", freshRev.sha);
      await loadDashboardData();
      if (!silent) alert("Item review queue se hata diya gaya.");
    } catch (e) {
      alert("Error: " + e.message);
    }
  }
