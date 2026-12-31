"""
generate_site.py: Dual-screen daily brief: browsable Index + swipe Reader.

Index (default landing screen): a scrollable, category-grouped list of every
article (headline, snippet, source, page) with a category chip bar for
quick jumps. Tapping a row opens the Reader at that article.

Reader: the full-screen, TikTok-style swipe deck. Swipe up for the next article in a category, swipe sideways to
change category. Reached by tapping an Index row, the "Start reading" button,
or a `#article-<id>` deep link (used by push notifications), and closed via
a back button that returns to the Index.

Notification schedule:
  Batch 1: Fired here, immediately after index.html is written
  Batch 2: 1:30 PM IST  (via cron → notify_scheduler.py)
  Batch 3: 4:30 PM IST  (via cron → notify_scheduler.py)
  Batch 4: 7:30 PM IST  (via cron → notify_scheduler.py)
"""
import json
import hashlib
import html as html_lib
import subprocess
import sys
from pathlib import Path

CATEGORY_META = {
    "Politics":       {"color": "#c8102e", "icon": "🏛️"},
    "Economy":        {"color": "#b45309", "icon": "📊"},
    "Business":       {"color": "#8a6100", "icon": "💼"},
    "India":          {"color": "#d9480f", "icon": "🇮🇳"},
    "World":          {"color": "#1d4ed8", "icon": "🌍"},
    "Sports":         {"color": "#15803d", "icon": "🏆"},
    "Science":        {"color": "#6d28d9", "icon": "🔬"},
    "Technology":     {"color": "#0369a1", "icon": "💻"},
    "Health":         {"color": "#0f766e", "icon": "🏥"},
    "Law":            {"color": "#9a3412", "icon": "⚖️"},
    "Environment":    {"color": "#3f6212", "icon": "🌿"},
    "Education":      {"color": "#a21caf", "icon": "📚"},
    "Culture":        {"color": "#be185d", "icon": "🎭"},
    "Infrastructure": {"color": "#475569", "icon": "🏗️"},
}
DEFAULT_META = {"color": "#374151", "icon": "📰"}

FAVICON_SVG = (
    "data:image/svg+xml,"
    "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
    "%3Crect width='32' height='32' rx='6' fill='%23c8102e'/%3E"
    "%3Crect x='6' y='7' width='20' height='4' rx='1' fill='%23ffffff'/%3E"
    "%3Crect x='6' y='14' width='9' height='11' rx='1' fill='%23ffd166'/%3E"
    "%3Crect x='17' y='14' width='9' height='2' fill='%23ffffff'/%3E"
    "%3Crect x='17' y='18' width='9' height='2' fill='%23ffffff'/%3E"
    "%3Crect x='17' y='22' width='6' height='2' fill='%23ffffff'/%3E"
    "%3C/svg%3E"
)

def generate_article_id(article):
    """Generate stable 8-char ID from headline + date for deep linking."""
    date = article.get('date', '2026-04-07')
    headline = article.get('headline', '')
    content = f"{date}:{headline}".encode('utf-8')
    return hashlib.md5(content).hexdigest()[:8]

def build_site(data: dict, output_dir: Path):
    (output_dir / "index.html").write_text(generate_html(data), encoding="utf-8")
    _trigger_batch_1()


def _trigger_batch_1():
    """
    Fire Batch 1 notifications immediately after the HTML is written.
    Runs notify_scheduler.py --batch 1 as a subprocess so that any
    import errors in the scheduler don't crash the site builder.
    NTFY_TOPIC must be set in the environment (passed through by digest.py).
    """
    import os
    ntfy_topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not ntfy_topic:
        print("ℹ️  NTFY_TOPIC not set, skipping Batch 1 notifications")
        return

    print("📲 Triggering Batch 1 notifications (immediate)…")
    try:
        result = subprocess.run(
            [sys.executable, "notify_scheduler.py", "--batch", "1"],
            capture_output=False,   # let output stream to the parent's stdout
            timeout=60,
        )
        if result.returncode != 0:
            print(f"⚠️  notify_scheduler.py exited with code {result.returncode}")
    except Exception as e:
        print(f"⚠️  Failed to trigger Batch 1 notifications: {e}")


# ──────────────────────────────────────────────────────────────────────────
# Page template. Plain string (NOT an f-string), so every brace below is
# literal CSS/JS, nothing needs doubling. Placeholders are %%TOKEN%% markers
# substituted via .replace() in generate_html(), in a deliberate order: safe
# server-controlled values first (DATE_STR, FAVICON), JSON blobs last, with
# DIGEST_JSON absolutely last since article text (Gemini-generated headlines
# and summaries) is the only content that could ever coincidentally contain
# a literal "%%...%%"-shaped substring. Putting it last means there is no
# later .replace() call left that could mistake such text for a placeholder.
# ──────────────────────────────────────────────────────────────────────────
PAGE_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
<meta name="theme-color" content="#c8102e">
<title>Daily Brief | %%DATE_STR%%</title>
<link rel="icon" type="image/svg+xml" href="%%FAVICON%%">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Playfair+Display:wght@700;800;900&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600&display=swap" rel="stylesheet">
<style>
:root {
  --paper: #fffdf8; --ink: #17130f; --muted: #5f574e; --rule: #e7dfd2;
  --serif: 'Playfair Display', Georgia, serif;
  --body: 'Source Serif 4', Georgia, serif;
}
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; -webkit-tap-highlight-color: transparent; }
html, body { width: 100%; height: 100%; overflow: hidden; font-family: 'Inter', -apple-system, sans-serif; background: var(--paper); color: var(--ink); }
button { font: inherit; color: inherit; background: none; border: none; cursor: pointer; }
a { color: inherit; }

/* ── Screens ── */
.screen { position: fixed; inset: 0; opacity: 0; visibility: hidden; pointer-events: none; transition: opacity 0.18s ease, visibility 0.18s; background: var(--paper); }
.screen.active { opacity: 1; visibility: visible; pointer-events: auto; }

/* ── Index screen ── */
#indexScreen { display: flex; flex-direction: column; }
.masthead { flex-shrink: 0; width: 100%; padding: 18px 20px 14px; }
.masthead-row { display: flex; align-items: flex-end; justify-content: space-between; gap: 14px; padding-bottom: 10px; border-bottom: 4px double var(--ink); }
.masthead-kicker { font-family: var(--serif); font-size: 36px; font-weight: 900; line-height: 1; letter-spacing: -0.02em; color: #c8102e; }
.masthead-date { font-family: var(--body); font-size: 15px; font-weight: 600; margin-top: 6px; }
.masthead-meta { margin-top: 8px; font-size: 11px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
.start-btn { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; white-space: nowrap; background: var(--ink); color: #fff; font-weight: 700; font-size: 12.5px; padding: 11px 15px; border-radius: 3px; }

.chip-nav { flex-shrink: 0; width: 100%; display: flex; gap: 8px; padding: 4px 20px 12px; overflow-x: auto; scrollbar-width: none; border-bottom: 1px solid var(--rule); }
.chip-nav::-webkit-scrollbar { display: none; }
.chip { display: inline-flex; align-items: center; gap: 6px; flex-shrink: 0; white-space: nowrap; background: #fff; border: 1.5px solid var(--cc); border-radius: 3px; padding: 7px 12px; font-size: 12.5px; font-weight: 700; color: var(--cc); }
.chip-count { opacity: 0.75; font-weight: 500; }
.chip.active { background: var(--cc); color: #fff; }

.index-list { flex: 1; min-height: 0; overflow-y: auto; -webkit-overflow-scrolling: touch; padding-bottom: 36px; }
.cat-section { display: grid; grid-template-columns: minmax(0, 1fr); column-gap: 24px; align-content: start; padding: 0 20px; }
.section-head { grid-column: 1 / -1; display: flex; align-items: center; gap: 9px; margin-top: 30px; border-bottom: 3px solid var(--cc); }
.sh-icon { font-size: 16px; }
.sh-name { background: var(--cc); color: #fff; font-size: 12px; font-weight: 800; letter-spacing: 0.12em; text-transform: uppercase; padding: 7px 12px; }
.sh-count { margin-left: auto; font-family: var(--serif); font-size: 20px; font-weight: 800; color: var(--cc); }

.row { display: flex; flex-direction: column; justify-content: flex-start; width: 100%; text-align: left; gap: 6px; padding: 16px 0; border-bottom: 1px solid var(--rule); }
.row:active { opacity: 0.7; }
.row-top { display: flex; align-items: center; gap: 6px; }
.row-flame { font-size: 12px; }
.row-source { font-size: 10.5px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; color: var(--cc); }
.row-more { opacity: 0.75; }
.row-headline { font-family: var(--serif); font-size: 19px; font-weight: 800; line-height: 1.25; }
.row-summary { font-family: var(--body); font-size: 14.5px; line-height: 1.5; color: var(--muted); overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }

/* First story of each section: a solid colour block */
.row.feature { grid-column: 1 / -1; background: var(--cc); color: #fff; border: none; padding: 20px 18px; margin: 12px 0 2px; }
.feature .row-source, .feature .row-summary { color: #fff; }
.feature .row-headline { font-size: 24px; line-height: 1.18; }
.row.lead { padding: 30px 22px; box-shadow: 8px 8px 0 #ffd166; margin-bottom: 14px; width: calc(100% - 8px); }
.lead .row-headline { font-size: clamp(30px, 7vw, 44px); font-weight: 900; line-height: 1.08; }
.lead .row-summary { font-size: 16px; -webkit-line-clamp: 3; }

.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100%; gap: 8px; padding: 40px 24px; text-align: center; }
.empty-state-icon { font-size: 40px; }
.empty-state-title { font-family: var(--serif); font-size: 22px; font-weight: 800; }
.empty-state-sub { font-size: 13px; color: var(--muted); }

/* ── Reader screen ── */
.outer { position: fixed; inset: 0; overflow: hidden; touch-action: none; }
.h-track { display: flex; height: 100%; will-change: transform; }
.cat-panel { flex-shrink: 0; width: 100vw; height: 100%; display: flex; flex-direction: column; overflow: hidden; }
.progress-row { flex-shrink: 0; height: 70px; display: flex; align-items: center; gap: 4px; padding: 0 18px 0 68px; background: var(--cc); }
.pseg { flex: 1; height: 4px; background: rgba(255,255,255,0.35); }
.pseg.done, .pseg.active { background: #fff; }
.v-feed { flex: 1; min-height: 0; overflow: hidden; position: relative; clip-path: inset(0); }
.v-track { display: flex; flex-direction: column; will-change: transform; }
.card { width: 100%; flex-shrink: 0; background: var(--paper); display: flex; flex-direction: column; overflow: hidden; }
.card.target-highlight .card-body { animation: pulse-highlight 1.5s ease-in-out 2; }
@keyframes pulse-highlight { 50% { background: #fff0b8; } }
.card-hero { flex-shrink: 0; background: var(--cc); color: #fff; padding: 8px max(22px, calc((100% - 640px) / 2)) 26px; }
.card-toprow { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 18px; }
.cat-pill { background: #fff; color: var(--cc); padding: 6px 11px; font-size: 11px; font-weight: 800; letter-spacing: 0.12em; }
.card-date { font-size: 12px; font-weight: 600; }
.card-headline { font-family: var(--serif); font-size: clamp(25px, 7vw, 40px); font-weight: 900; line-height: 1.14; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 6; -webkit-box-orient: vertical; }
.card-body { flex: 1; min-height: 0; display: flex; flex-direction: column; padding: 22px max(22px, calc((100% - 640px) / 2)) 20px; }
.summary-wrap { flex: 1; min-height: 0; overflow: hidden; }
.card-summary { font-family: var(--body); font-size: 18px; line-height: 1.6; overflow: hidden; display: -webkit-box; -webkit-box-orient: vertical; }
.card-summary::first-letter { float: left; font-family: var(--serif); font-size: 56px; font-weight: 900; line-height: 0.95; padding: 3px 8px 0 0; color: var(--cc); }
.card-footer { flex-shrink: 0; display: flex; align-items: center; border-top: 3px solid var(--cc); padding-top: 14px; margin-top: 14px; }
.src-chip { display: inline-flex; align-items: center; gap: 7px; background: var(--cc); color: #fff; border-radius: 3px; padding: 11px 15px; font-size: 13px; font-weight: 700; text-decoration: none; }

.back-btn { position: fixed; top: 16px; left: 16px; z-index: 500; width: 38px; height: 38px; border-radius: 50%; background: #fff; color: var(--ink); box-shadow: 0 3px 12px rgba(0,0,0,0.25); display: flex; align-items: center; justify-content: center; }

.cat-flash { position: fixed; inset: 0; z-index: 600; pointer-events: none; opacity: 0; transition: opacity 0.12s; display: flex; align-items: center; justify-content: center; flex-direction: column; gap: 8px; color: #fff; }
.cat-flash.on { opacity: 1; }
.cf-icon { font-size: 46px; }
.cf-name { font-family: var(--serif); font-size: 36px; font-weight: 900; }
.hint { position: fixed; display: flex; flex-direction: column; align-items: center; gap: 4px; pointer-events: none; z-index: 400; opacity: 0; transition: opacity 0.6s ease; }
.hint.visible { opacity: 1; }
.hint.gone { opacity: 0 !important; transition: opacity 0.4s; }
.hint-pill, .hint-arr { background: var(--ink); color: #fff; border-radius: 100px; }
.hint-pill { font-size: 10px; font-weight: 700; letter-spacing: 0.1em; text-transform: uppercase; padding: 6px 13px; }
.hint-arr { width: 28px; height: 28px; display: flex; align-items: center; justify-content: center; }
.h-up { bottom: 84px; left: 50%; transform: translateX(-50%); }
.h-right { top: 55%; right: 12px; }

button:focus-visible, a:focus-visible { outline: 3px solid #1d4ed8; outline-offset: 2px; }
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.001ms !important; animation-iteration-count: 1 !important; transition-duration: 0.001ms !important; }
}
@media (min-width: 720px) {
  .masthead, .chip-nav, .cat-section { max-width: 920px; margin-inline: auto; }
  .cat-section { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
</head>
<body>

<!-- INDEX SCREEN: default landing page: browsable, category-grouped list -->
<div class="screen" id="indexScreen">
  <header class="masthead">
    <div class="masthead-row">
      <div>
        <h1 class="masthead-kicker">Daily Brief</h1>
        <div class="masthead-date" id="mastheadDate"></div>
      </div>
      <button class="start-btn" id="startBtn" type="button">
        Start reading
        <svg width="12" height="12" viewBox="0 0 12 12" fill="none"><path d="M2 6h8M6 2l4 4-4 4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
      </button>
    </div>
    <div class="masthead-meta" id="mastheadMeta"></div>
  </header>
  <nav class="chip-nav" id="chipNav" aria-label="Categories"></nav>
  <main class="index-list" id="indexList"></main>
</div>

<!-- READER SCREEN: full-screen swipe deck, opened from the Index -->
<div class="screen" id="readerScreen">
  <button class="back-btn" id="backBtn" type="button" aria-label="Back to index">
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M10 3L4 8l6 5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
  </button>
  <div class="outer" id="outer"><div class="h-track" id="hTrack"></div></div>
  <div class="hint h-up" id="hintUp"><span class="hint-arr">↑</span><span class="hint-pill">Swipe up</span></div>
  <div class="hint h-right" id="hintRight"><span class="hint-arr">→</span><span class="hint-pill">Next category</span></div>
  <div class="cat-flash" id="catFlash"><span class="cf-icon" id="cfIcon"></span><span class="cf-name" id="cfName"></span></div>
</div>

<script>
const DIGEST = %%DIGEST_JSON%%;
const CAT_META = %%CAT_META_JSON%%;
const DEFAULT_META = { color: "#374151", icon: "📰" };

// ── Safety helpers ───────────────────────────────────────────────────────
// Article text comes from Gemini's reading of the newspaper PDFs, so it is
// technically external content (e.g. "AT&T", "R&D", or worse). Escape every
// dynamic string before it goes into innerHTML.
function esc(str) {
  const d = document.createElement('div');
  d.textContent = str == null ? '' : String(str);
  return d.innerHTML.replace(/"/g, '&quot;');
}
function slugify(s) {
  return String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '') || 'cat';
}

// ── Shared data (used by both Index and Reader) ─────────────────────────
const allArts = [...DIGEST.articles].sort((a, b) => (b.importance || 0) - (a.importance || 0));
const byCategory = {};
for (const art of allArts) {
  const c = art.category || "India";
  (byCategory[c] || (byCategory[c] = [])).push(art);
}
const sortedCats = Object.keys(byCategory).sort(
  (a, b) => (byCategory[b][0].importance || 0) - (byCategory[a][0].importance || 0)
);

// ── Screen switching ─────────────────────────────────────────────────────
const indexScreen  = document.getElementById('indexScreen');
const readerScreen = document.getElementById('readerScreen');

function showIndex() {
  readerScreen.classList.remove('active');
  indexScreen.classList.add('active');
}
function showReader() {
  indexScreen.classList.remove('active');
  readerScreen.classList.add('active');
  initHintsOnce();
}

// ── Index screen ─────────────────────────────────────────────────────────
function buildIndex() {
  const chipNav      = document.getElementById('chipNav');
  const indexList    = document.getElementById('indexList');
  const mastheadDate = document.getElementById('mastheadDate');
  const mastheadMeta = document.getElementById('mastheadMeta');
  const startBtn     = document.getElementById('startBtn');

  mastheadDate.textContent = DIGEST.date || 'Today';
  const totalArticles = DIGEST.total_articles ?? allArts.length;
  const totalPapers   = (DIGEST.newspapers || []).length;
  mastheadMeta.textContent = totalArticles
    ? `${totalArticles} article${totalArticles === 1 ? '' : 's'} · ${totalPapers} newspaper${totalPapers === 1 ? '' : 's'}`
    : 'No articles yet';

  if (!allArts.length) {
    startBtn.style.display = 'none';
  } else {
    startBtn.addEventListener('click', () => openReader(allArts[0].article_id));
  }

  chipNav.innerHTML = '';
  indexList.innerHTML = '';

  if (!sortedCats.length) {
    indexList.innerHTML =
      '<div class="empty-state">' +
        '<div class="empty-state-icon">📭</div>' +
        '<div class="empty-state-title">No articles yet</div>' +
        '<div class="empty-state-sub">Check back after the next digest run</div>' +
      '</div>';
    return;
  }

  const chips = [];
  sortedCats.forEach((cat, ci) => {
    const m    = CAT_META[cat] || DEFAULT_META;
    const arts = byCategory[cat];
    const slug = 'sec-' + slugify(cat);

    const chip = document.createElement('button');
    chip.type = 'button';
    chip.className = 'chip' + (ci === 0 ? ' active' : '');
    chip.style.setProperty('--cc', m.color);
    chip.innerHTML = `<span>${m.icon}</span><span>${esc(cat)}</span><span class="chip-count">${arts.length}</span>`;
    chip.addEventListener('click', () => {
      const sec = document.getElementById(slug);
      if (sec) sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
    chipNav.appendChild(chip);
    chips.push(chip);

    const section = document.createElement('section');
    section.className = 'cat-section';
    section.id = slug;

    const head = document.createElement('div');
    head.className = 'section-head';
    head.style.setProperty('--cc', m.color);
    head.innerHTML = `<span class="sh-icon">${m.icon}</span><span class="sh-name">${esc(cat)}</span><span class="sh-count">${arts.length}</span>`;
    section.appendChild(head);

    arts.forEach((art, ai) => {
      const row = buildRow(art, m);
      if (ai === 0) row.classList.add('feature');
      if (ai === 0 && ci === 0) row.classList.add('lead');
      section.appendChild(row);
    });
    indexList.appendChild(section);
  });

  setupChipObserver(chips);
}

function buildRow(art, m) {
  const src   = art.sources && art.sources[0];
  const extra = (art.sources && art.sources.length > 1) ? art.sources.length - 1 : 0;
  const srcLabel = src
    ? `${esc(src.newspaper || '')} · Pg ${src.page || 1}${extra ? ` <span class="row-more">+${extra} more</span>` : ''}`
    : '';
  const flame = (art.importance || 0) >= 8 ? '<span class="row-flame">🔥</span>' : '';

  const row = document.createElement('button');
  row.type = 'button';
  row.className = 'row';
  row.style.setProperty('--cc', m.color);
  row.dataset.articleId = art.article_id;
  row.innerHTML = `
    <div class="row-top">
      ${flame}
      <span class="row-source">${srcLabel}</span>
    </div>
    <div class="row-headline">${esc(art.headline)}</div>
    <div class="row-summary">${esc(art.summary)}</div>
  `;
  row.addEventListener('click', () => openReader(art.article_id));
  return row;
}

let chipObserver = null;
function setupChipObserver(chips) {
  const indexList = document.getElementById('indexList');
  const sections  = sortedCats.map(cat => document.getElementById('sec-' + slugify(cat)));
  if (chipObserver) chipObserver.disconnect();
  chipObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (!entry.isIntersecting) return;
      const idx = sections.indexOf(entry.target);
      if (idx === -1) return;
      chips.forEach(c => c.classList.remove('active'));
      chips[idx].classList.add('active');
      chips[idx].scrollIntoView({ behavior: 'smooth', inline: 'center', block: 'nearest' });
    });
  }, { root: indexList, rootMargin: '-10% 0px -75% 0px', threshold: 0 });
  sections.forEach(s => s && chipObserver.observe(s));
}

// ── Reader screen (swipe-based) ──────
let catIdx = 0, vpW = 0, vpH = 0;
const panels    = [];
const outer     = document.getElementById('outer');
const hTrack    = document.getElementById('hTrack');
const hintUp    = document.getElementById('hintUp');
const hintRight = document.getElementById('hintRight');
const catFlash  = document.getElementById('catFlash');
const cfIcon    = document.getElementById('cfIcon');
const cfName    = document.getElementById('cfName');
const backBtn   = document.getElementById('backBtn');

function buildAllReaderPanels() {
  vpW = outer.offsetWidth; vpH = outer.offsetHeight;
  hTrack.innerHTML = ''; panels.length = 0;

  sortedCats.forEach((cat, ci) => {
    const m    = CAT_META[cat] || DEFAULT_META;
    const arts = byCategory[cat];
    const panel = document.createElement('div');
    panel.className = 'cat-panel';
    panel.id = `cat-panel-${ci}`;
    panel.style.setProperty('--cc', m.color);
    panel.innerHTML = `<div class="progress-row" id="prow-${ci}" style="--cc:${m.color}"></div><div class="v-feed" id="vfeed-${ci}"><div class="v-track" id="vtrack-${ci}"></div></div>`;
    hTrack.appendChild(panel);

    const pRow   = panel.querySelector(`#prow-${ci}`);
    const vFeed  = panel.querySelector(`#vfeed-${ci}`);
    const vTrack = panel.querySelector(`#vtrack-${ci}`);
    const cardH  = vFeed.getBoundingClientRect().height || vpH;

    arts.forEach((art, ai) => {
      const card = buildCard(art, cardH, m, cat, ai);
      card.id = `article-${art.article_id}`;
      vTrack.appendChild(card);
    });

    panels.push({ pRow, vFeed, vTrack, articles: arts, artIdx: 0 });
    buildPRow(ci);
  });

  hTrack.style.transition = 'none';
  hTrack.style.transform = 'translateX(0)';
  if (panels.length) syncV(0, false);
}

function buildCard(art, h, m, cat, articleIndex) {
  const src = art.sources && art.sources[0];
  // Direct PDF link with #page=N - respected by all modern browser PDF viewers
  // when the file is opened via a link click (Chrome, Firefox, Safari, Edge).
  // Falls back to the Telegram source URL if no PDF is available.
  const href = (src && src.pdf_filename)
    ? ('pdfs/' + src.pdf_filename + '#page=' + (src.page || 1))
    : ((src && src.telegram_url) || '#');
  const card = document.createElement('div');
  card.className = 'card';
  card.dataset.articleId = art.article_id;
  card.style.height = h + 'px';
  card.style.setProperty('--cc', m.color);
  card.innerHTML = `
    <div class="card-hero">
      <div class="card-toprow">
        <div class="cat-pill">${esc(cat.toUpperCase())}</div>
        <div class="card-date">${esc(DIGEST.date)}</div>
      </div>
      <div class="card-headline">${esc(art.headline)}</div>
    </div>
    <div class="card-body">
      <div class="summary-wrap"><div class="card-summary">${esc(art.summary)}</div></div>
      <div class="card-footer">
        ${src ? `<a class="src-chip" href="${esc(href)}" target="_blank" rel="noopener" onclick="event.stopPropagation()">${esc(src.newspaper)} &middot; Pg ${esc(src.page || 1)} &#8599;</a>` : ''}
      </div>
    </div>`;
  return card;
}

// Show only whole lines of the summary, whatever the screen height.
function fitSummaries() {
  document.querySelectorAll('.card-summary').forEach(el => {
    const line = parseFloat(getComputedStyle(el).lineHeight);
    el.style.webkitLineClamp = Math.max(1, Math.floor(el.parentElement.clientHeight / line));
  });
}

function buildPRow(ci) {
  const p = panels[ci], ai = p.artIdx;
  p.pRow.innerHTML = '';
  p.articles.forEach((_, i) => {
    const seg = document.createElement('div');
    seg.className = 'pseg' + (i < ai ? ' done' : i === ai ? ' active' : '');
    p.pRow.appendChild(seg);
  });
}

function syncV(ci, animated) {
  const p = panels[ci], h = p.vFeed.getBoundingClientRect().height;
  p.vTrack.style.transition = animated ? 'transform 0.35s cubic-bezier(0.4,0,0.2,1)' : 'none';
  p.vTrack.style.transform = `translateY(${-p.artIdx * h}px)`;
  buildPRow(ci);
}

// General-purpose jump: used by row taps, the Start button, and deep links.
function openReader(articleId, isDeepLink) {
  const ci = sortedCats.findIndex(cat => byCategory[cat].some(a => a.article_id === articleId));
  if (ci === -1) return;
  const ai = byCategory[sortedCats[ci]].findIndex(a => a.article_id === articleId);
  if (ai === -1) return;

  catIdx = ci;
  hTrack.style.transition = 'none';
  hTrack.style.transform = `translateX(${-ci * vpW}px)`;
  panels[ci].artIdx = ai;
  syncV(ci, false);

  showReader();
  history.replaceState(null, '', '#article-' + articleId);

  if (isDeepLink) {
    const card = document.getElementById('article-' + articleId);
    if (card) {
      card.classList.add('target-highlight');
      setTimeout(() => card.classList.remove('target-highlight'), 3000);
    }
  }
}

function closeReader() {
  showIndex();
  history.replaceState(null, '', window.location.pathname + window.location.search);
}

function goArt(d) {
  const p = panels[catIdx];
  if (!p) return;
  const n = Math.max(0, Math.min(p.artIdx + d, p.articles.length - 1));
  if (n === p.artIdx && d !== 0) return;
  p.artIdx = n; syncV(catIdx, true); dismiss();
}

function goCat(idx, animated = true) {
  idx = Math.max(0, Math.min(idx, sortedCats.length - 1));
  if (idx === catIdx && animated) return;
  const prev = catIdx; catIdx = idx;
  hTrack.style.transition = animated ? 'transform 0.38s cubic-bezier(0.4,0,0.2,1)' : 'none';
  hTrack.style.transform = `translateX(${-catIdx * vpW}px)`;
  if (animated && idx !== prev) {
    const m = CAT_META[sortedCats[idx]] || DEFAULT_META;
    catFlash.style.background = m.color + 'f2';
    cfIcon.textContent = m.icon; cfName.textContent = sortedCats[idx];
    catFlash.classList.add('on'); setTimeout(() => catFlash.classList.remove('on'), 500);
  }
  dismiss();
}

let dismissed = false;
function dismiss() {
  if (dismissed) return; dismissed = true;
  hintUp.classList.remove('visible'); hintRight.classList.remove('visible');
  hintUp.classList.add('gone'); hintRight.classList.add('gone');
}

// Hints are scheduled once, the first time the reader ever opens (not on
// page load). The parent #readerScreen sits at opacity:0 while inactive,
// so even if this timer fires while the index is showing, the hint stays
// invisible; it will simply appear next time the reader is open.
let hintsInitialized = false;
function initHintsOnce() {
  if (hintsInitialized) return;
  hintsInitialized = true;
  const KEY = 'dailyBriefHintSeen';
  try {
    if (!localStorage.getItem(KEY)) {
      localStorage.setItem(KEY, '1');
      setTimeout(() => { if (!dismissed) { hintUp.classList.add('visible'); hintRight.classList.add('visible'); } }, 2500);
    }
  } catch (e) { /* localStorage unavailable (e.g. private browsing), so skip hints */ }
}

backBtn.addEventListener('click', closeReader);

// ── Gestures: scoped to #outer, so they're automatically inert whenever
// the reader screen is inactive (pointer-events:none redirects hit-testing
// to the Index screen beneath it; no extra guard needed). ──────────────────
let tsX = 0, tsY = 0, tcX = 0, tcY = 0, axis = null, drag = false;
outer.addEventListener('touchstart', e => {
  tsX = e.touches[0].clientX; tsY = e.touches[0].clientY; tcX = 0; tcY = 0; axis = null; drag = true;
  hTrack.style.transition = 'none';
  const p = panels[catIdx]; if (p) p.vTrack.style.transition = 'none';
}, { passive: true });

outer.addEventListener('touchmove', e => {
  if (!drag) return;
  const dx = e.touches[0].clientX - tsX, dy = e.touches[0].clientY - tsY;
  tcX = dx; tcY = dy;
  if (!axis && (Math.abs(dx) > 8 || Math.abs(dy) > 8)) axis = Math.abs(dx) > Math.abs(dy) ? 'h' : 'v';
  if (!axis) return;
  e.preventDefault();
  if (axis === 'h') {
    const edge = (catIdx === 0 && dx > 0) || (catIdx === sortedCats.length - 1 && dx < 0);
    hTrack.style.transform = `translateX(${-catIdx * vpW + dx * (edge ? 0.14 : 1)}px)`;
  } else {
    const p = panels[catIdx], h = p.vFeed.getBoundingClientRect().height;
    const edge = (p.artIdx === 0 && dy > 0) || (p.artIdx === p.articles.length - 1 && dy < 0);
    p.vTrack.style.transform = `translateY(${-p.artIdx * h + dy * (edge ? 0.14 : 1)}px)`;
  }
}, { passive: false });

outer.addEventListener('touchend', () => {
  if (!drag) return; drag = false;
  if (axis === 'h') {
    const t = vpW * .2;
    if (tcX < -t) goCat(catIdx + 1);
    else if (tcX > t) goCat(catIdx - 1);
    else { hTrack.style.transition = 'transform 0.3s cubic-bezier(.4,0,.2,1)'; hTrack.style.transform = `translateX(${-catIdx * vpW}px)`; }
  } else if (axis === 'v') {
    const t = vpH * .2;
    if (tcY < -t) goArt(1);
    else if (tcY > t) goArt(-1);
    else { const p = panels[catIdx], h = p.vFeed.getBoundingClientRect().height; p.vTrack.style.transition = 'transform 0.3s cubic-bezier(.4,0,.2,1)'; p.vTrack.style.transform = `translateY(${-p.artIdx * h}px)`; }
  }
  axis = null;
}, { passive: true });

document.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (readerScreen.classList.contains('active')) { e.preventDefault(); closeReader(); }
    return;
  }
  if (!readerScreen.classList.contains('active')) return;
  if (e.key === 'ArrowDown' || e.key === ' ') { e.preventDefault(); goArt(1); }
  if (e.key === 'ArrowUp') { e.preventDefault(); goArt(-1); }
  if (e.key === 'ArrowRight') { e.preventDefault(); goCat(catIdx + 1); }
  if (e.key === 'ArrowLeft') { e.preventDefault(); goCat(catIdx - 1); }
});

let wl = false;
outer.addEventListener('wheel', e => {
  e.preventDefault(); if (wl) return; wl = true;
  Math.abs(e.deltaX) > Math.abs(e.deltaY) ? goCat(catIdx + (e.deltaX > 0 ? 1 : -1)) : goArt(e.deltaY > 0 ? 1 : -1);
  setTimeout(() => wl = false, 500);
}, { passive: false });

window.addEventListener('resize', () => {
  vpW = outer.offsetWidth; vpH = outer.offsetHeight;
  hTrack.style.transition = 'none';
  hTrack.style.transform = `translateX(${-catIdx * vpW}px)`;
  panels.forEach(p => {
    const h = p.vFeed.getBoundingClientRect().height;
    p.vTrack.querySelectorAll('.card').forEach(c => c.style.height = h + 'px');
    p.vTrack.style.transition = 'none';
    p.vTrack.style.transform = `translateY(${-p.artIdx * h}px)`;
  });
  fitSummaries();
});

// ── Init ──────────────────────────────────────────────────────────────────
// No hash → show the Index immediately. A #article-<id> hash (from a push
// notification) → skip the Index entirely and jump straight into the
// Reader once layout has settled (200ms, same as the original deep-link
// timing) so card heights are measured correctly before the jump.
function init() {
  buildIndex();
  buildAllReaderPanels();
  fitSummaries();
  if (document.fonts) document.fonts.ready.then(fitSummaries);

  const hash  = window.location.hash;
  const rawId = hash.startsWith('#article-') ? hash.slice(9) : (hash ? hash.slice(1) : '');
  const target = rawId && DIGEST.articles.find(a => a.article_id === rawId);

  if (target) {
    setTimeout(() => openReader(target.article_id, true), 200);
  } else {
    showIndex();
  }
}

init();
</script>
</body>
</html>
'''


def generate_html(data: dict) -> str:
    date_str        = data.get("date", "Today")
    articles        = data.get("articles", [])
    newspapers      = data.get("newspapers", [])
    total_articles  = data.get("total_articles", len(articles))

    # Add article IDs to the digest for notify_scheduler.py's deep links.
    for article in articles:
        article['article_id'] = generate_article_id(article)

    digest_payload = {
        "date":           date_str,
        "articles":       articles,
        "newspapers":     newspapers,
        "total_articles": total_articles,
    }

    html = PAGE_TEMPLATE
    html = html.replace("%%DATE_STR%%", html_lib.escape(str(date_str)))
    html = html.replace("%%FAVICON%%", FAVICON_SVG)
    html = html.replace("%%CAT_META_JSON%%", json.dumps(CATEGORY_META, ensure_ascii=False))
    html = html.replace("%%DIGEST_JSON%%", json.dumps(digest_payload, ensure_ascii=False).replace("</", "<\\/"))
    return html
