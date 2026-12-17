#!/usr/bin/env python3
"""
Local soccer-only viewer sourced from Duel's public BetBy sports feed.
Strips betting markets/odds entirely.

Live video is shown by embedding the site's own official stream player
(start3.sptpub.com/rindles.html). The list of stream sources for a match
comes from the public endpoint /api/v1/auth_rindles/brand/{brand}/{eventId},
which returns data with only Origin/Referer headers (no session, no token,
no DRM). We never touch the raw HLS (edg02.smytdryt.live) or any signed
token: the official player resolves that itself, exactly as duel.com does.
"""
import gzip
import json
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BRAND = "2482975601191952386"
API_HOST = "https://api-a-c7818b61-600.sptpub.com"
SOCCER_SPORT_ID = "1"
POLL_SECONDS = 8
PORT = 8765

HEADERS = {
    "Origin": "https://duel.com",
    "Referer": "https://duel.com/",
    "Accept": "*/*",
    "Accept-Encoding": "gzip",
}


def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10) as resp:
        raw = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        return json.loads(raw.decode("utf-8"))


def fetch_feed(path_prefix):
    """Two-step bootstrap: /.../en/0 returns a tiny checksum header with the
    current version; re-requesting with that version returns the full
    sports/categories/tournaments/events snapshot."""
    bootstrap = fetch_json(f"{API_HOST}{path_prefix}/0")
    version = bootstrap.get("version", 0)
    return fetch_json(f"{API_HOST}{path_prefix}/{version}")


_lock = threading.Lock()
_matches = {}          # id -> clean match dict
_status_text = {}      # match_status code (str) -> human text
_rindles_cache = {}    # event_id -> (ts, [stream urls])
RINDLE_TTL = 60        # seconds before re-checking a match's stream list


def load_status_descriptions():
    global _status_text
    try:
        data = fetch_json(f"{API_HOST}/api/v1/descriptions/statuses/en")
        _status_text = {str(k): v for k, v in data.items()}
    except Exception as e:
        print("status descriptions fetch failed:", e)


def fetch_rindles(event_id):
    """Stream sources for one match, from the public rindles endpoint.
    Returns a list of embed URLs (empty list = no broadcast). Cached briefly."""
    with _lock:
        ts, urls = _rindles_cache.get(event_id, (0, None))
        if urls is not None and time.time() - ts < RINDLE_TTL:
            return urls
    try:
        data = fetch_json(f"{API_HOST}/api/v1/auth_rindles/brand/{BRAND}/{event_id}")
        urls = data if isinstance(data, list) else []
    except Exception as e:
        print("[rindles] error:", e)
        urls = []
    with _lock:
        _rindles_cache[event_id] = (time.time(), urls)
    return urls


def clean_event(event_id, ev, tournaments, categories, is_live):
    desc = ev.get("desc", {})
    if desc.get("sport") != SOCCER_SPORT_ID:
        return None
    competitors = desc.get("competitors", [])
    home = competitors[0] if len(competitors) > 0 else {}
    away = competitors[1] if len(competitors) > 1 else {}
    tournament = tournaments.get(desc.get("tournament"), {})
    category = categories.get(desc.get("category"), {})
    state = ev.get("state", {})
    score = ev.get("score", {})
    match_status = state.get("match_status")

    return {
        "id": event_id,
        "slug": desc.get("slug"),
        "scheduled": desc.get("scheduled"),
        "country": category.get("name"),
        "league": tournament.get("name"),
        "home": home.get("name"),
        "away": away.get("name"),
        "home_abbr": home.get("abbreviation"),
        "away_abbr": away.get("abbreviation"),
        "is_live": is_live,
        "match_status": match_status,
        "status_text": _status_text.get(str(match_status), "Scheduled"),
        "clock": state.get("clock"),
        "score": {
            "home": score.get("home_score"),
            "away": score.get("away_score"),
        } if score else None,
        "statistics": score.get("statistics") if score else None,
        "period_scores": score.get("period_scores") if score else None,
    }


def poll_loop():
    load_status_descriptions()
    while True:
        try:
            live = fetch_feed(f"/api/v5/live/brand/{BRAND}/en")
            pre = fetch_feed(f"/api/v5/prematch/brand/{BRAND}/en")

            fresh = {}

            tournaments = pre.get("tournaments", {})
            categories = pre.get("categories", {})
            for eid, ev in pre.get("events", {}).items():
                cleaned = clean_event(eid, ev, tournaments, categories, is_live=False)
                if cleaned:
                    fresh[eid] = cleaned

            tournaments_l = live.get("tournaments", {})
            categories_l = live.get("categories", {})
            for eid, ev in live.get("events", {}).items():
                cleaned = clean_event(eid, ev, tournaments_l, categories_l, is_live=True)
                if cleaned:
                    fresh[eid] = cleaned  # live overrides prematch for same id

            with _lock:
                _matches.clear()
                _matches.update(fresh)
            print(f"[poll] {len(fresh)} soccer matches ({sum(1 for m in fresh.values() if m['is_live'])} live)")
        except Exception as e:
            print("[poll] error:", e)
        time.sleep(POLL_SECONDS)


INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Soccer</title>
<style>
  body { font-family: -apple-system, Helvetica, Arial, sans-serif; background:#0f1115; color:#e8e8e8; margin:0; }
  header { padding:16px 20px; background:#161a21; position:sticky; top:0; }
  h1 { margin:0; font-size:20px; }
  .list { padding:12px; display:flex; flex-direction:column; gap:8px; max-width:720px; margin:0 auto; }
  .match { background:#1a1f28; border-radius:10px; padding:12px 16px; cursor:pointer; display:flex; justify-content:space-between; align-items:center; }
  .match:hover { background:#232a36; }
  .teams { display:flex; flex-direction:column; gap:4px; }
  .league { font-size:11px; color:#8a93a3; }
  .live-badge { color:#ff4d4d; font-weight:600; font-size:11px; }
  .score { font-weight:700; font-size:16px; min-width:50px; text-align:right; }
  .time { font-size:12px; color:#8a93a3; min-width:70px; text-align:right; }
  .empty { padding:40px; text-align:center; color:#8a93a3; }
</style>
</head>
<body>
<header><h1>Soccer</h1></header>
<div class="list" id="list"><div class="empty">Loading…</div></div>
<script>
function fmtTime(m){
  if (m.is_live) return m.clock ? m.clock.match_time : m.status_text;
  const d = new Date(m.scheduled*1000);
  return d.toLocaleString([], {month:'short', day:'numeric', hour:'2-digit', minute:'2-digit'});
}
async function load(){
  const res = await fetch('/api/matches');
  const matches = await res.json();
  const list = document.getElementById('list');
  if (!matches.length){ list.innerHTML = '<div class="empty">No soccer matches right now</div>'; return; }
  matches.sort((a,b)=> (b.is_live - a.is_live) || (a.scheduled - b.scheduled));
  list.innerHTML = matches.map(m => `
    <div class="match" onclick="location.href='/match.html?id=${m.id}'">
      <div class="teams">
        <div>${m.home} vs ${m.away}</div>
        <div class="league">${m.country || ''} · ${m.league || ''}</div>
        ${m.is_live ? '<div class="live-badge">● LIVE</div>' : ''}
      </div>
      <div class="score">${m.score ? m.score.home + ' - ' + m.score.away : ''}</div>
      <div class="time">${fmtTime(m)}</div>
    </div>
  `).join('');
}
load();
setInterval(load, 8000);
</script>
</body>
</html>
"""

MATCH_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Match</title>
<style>
  body { font-family: -apple-system, Helvetica, Arial, sans-serif; background:#0f1115; color:#e8e8e8; margin:0; }
  .wrap { max-width:720px; margin:0 auto; padding:16px; }
  a.back { color:#8a93a3; text-decoration:none; font-size:13px; }
  h1 { font-size:22px; margin:16px 0 4px; }
  .league { color:#8a93a3; font-size:13px; margin-bottom:16px; }
  .scoreboard { background:#1a1f28; border-radius:12px; padding:20px; display:flex; justify-content:space-around; align-items:center; text-align:center; }
  .team { font-size:16px; font-weight:600; }
  .score { font-size:36px; font-weight:800; }
  .status { text-align:center; color:#ff4d4d; margin-top:10px; font-size:13px; }
  .stats { margin-top:20px; background:#1a1f28; border-radius:12px; padding:16px; }
  .stat-row { display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid #262c37; font-size:14px; }
  .stat-row:last-child { border-bottom:none; }
  #video { margin-top:16px; }
  .frame { position:relative; width:100%; padding-top:56.25%; background:#000; border-radius:12px; overflow:hidden; }
  .frame iframe { position:absolute; inset:0; width:100%; height:100%; border:none; }
  .no-video { background:#1a1f28; border-radius:12px; padding:30px; text-align:center; color:#8a93a3; }
  .picker { display:flex; gap:8px; margin-bottom:8px; }
  .picker button { background:#1a1f28; color:#8a93a3; border:1px solid #262c37; border-radius:8px; padding:6px 12px; cursor:pointer; font-size:12px; }
  .picker button.on { color:#e8e8e8; border-color:#ff4d4d; }
</style>
</head>
<body>
<div class="wrap">
  <a class="back" href="/">&larr; back</a>
  <div id="video"></div>
  <div id="content">Loading…</div>
</div>
<script>
const BRAND = '2482975601191952386';
const RINDLE_BASE = 'https://start3.sptpub.com/rindles.html?authorized=true&brandId=' + BRAND + '&parent=duel.com&parent=start3.sptpub.com';
const id = new URLSearchParams(location.search).get('id');
let videoReady = false;

function videoUrl(index){
  return RINDLE_BASE + '&currentRindleIndex=' + index + '&eventId=' + id;
}

function statRow(label, home, away){
  if (home === undefined || home === null) return '';
  return `<div class="stat-row"><span>${home}</span><span>${label}</span><span>${away}</span></div>`;
}

async function loadVideo(){
  if (videoReady) return;
  const res = await fetch('/api/matches/' + id + '/stream');
  const streams = await res.json();
  const box = document.getElementById('video');
  if (!streams || !streams.length){
    box.innerHTML = '<div class="no-video">No live broadcast for this match.</div>';
    return;
  }
  let picker = '';
  if (streams.length > 1){
    picker = '<div class="picker">' + streams.map((s, i) =>
      `<button data-i="${i}" class="${i === 0 ? 'on' : ''}">Source ${i + 1}</button>`
    ).join('') + '</div>';
  }
  box.innerHTML = picker + '<div class="frame"><iframe src="' + videoUrl(0) + '" allow="autoplay" allowfullscreen scrolling="no"></iframe></div>';
  videoReady = true;
  box.querySelectorAll('.picker button').forEach(btn => {
    btn.onclick = () => {
      box.querySelectorAll('.picker button').forEach(b => b.classList.remove('on'));
      btn.classList.add('on');
      box.querySelector('iframe').src = videoUrl(+btn.dataset.i);
    };
  });
}

async function render(){
  const res = await fetch('/api/matches/' + id);
  if (!res.ok){ document.getElementById('content').innerHTML = '<p>Match not found (may have finished or feed rotated).</p>'; return; }
  const m = await res.json();
  const stats = m.statistics || {};
  document.getElementById('content').innerHTML = `
    <h1>${m.home} vs ${m.away}</h1>
    <div class="league">${m.country || ''} · ${m.league || ''}</div>
    <div class="scoreboard">
      <div class="team">${m.home}</div>
      <div class="score">${m.score ? m.score.home + ' - ' + m.score.away : 'vs'}</div>
      <div class="team">${m.away}</div>
    </div>
    <div class="status">${m.is_live ? '● LIVE · ' + (m.clock ? m.clock.match_time : '') : m.status_text}</div>
    <div class="stats">
      ${statRow('Yellow cards', stats.yellow_cards && stats.yellow_cards.home, stats.yellow_cards && stats.yellow_cards.away)}
      ${statRow('Red cards', stats.red_cards && stats.red_cards.home, stats.red_cards && stats.red_cards.away)}
      ${statRow('Corners', stats.corners && stats.corners.home, stats.corners && stats.corners.away)}
      ${!Object.keys(stats).length ? '<div class="stat-row"><span>No stats yet</span></div>' : ''}
    </div>
  `;
  if (m.is_live) loadVideo();
}
render();
setInterval(render, 8000);
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # quiet

    def _json(self, obj, status=200):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _html(self, html, status=200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            self._html(INDEX_HTML)
        elif path == "/match.html":
            self._html(MATCH_HTML)
        elif path == "/api/matches":
            with _lock:
                self._json(list(_matches.values()))
        elif path.startswith("/api/matches/"):
            rest = path[len("/api/matches/"):]
            parts = rest.split("/")
            mid = parts[0]
            if len(parts) == 2 and parts[1] == "stream":
                self._json(fetch_rindles(mid))
                return
            with _lock:
                m = _matches.get(mid)
            if m:
                self._json(m)
            else:
                self._json({"error": "not found"}, status=404)
        else:
            self._json({"error": "not found"}, status=404)


if __name__ == "__main__":
    t = threading.Thread(target=poll_loop, daemon=True)
    t.start()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Soccer viewer running at http://127.0.0.1:{PORT}")
    server.serve_forever()
