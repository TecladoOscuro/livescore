# Livescore

Lightweight live-scores web app. Shows live and upcoming soccer (and other sports) with scores, stats, and embedded live video. No accounts, no ads, no betting odds.

## Live site

https://tecladooscuro.github.io/livescore/

## Features

- Live + upcoming **soccer** by default, plus 50+ other sports (Basketball, Tennis, eSoccer, Counter-Strike, …).
- Clean match list: teams, league, kickoff time, live clock, score, winner highlight.
- Filters: search by team, live-only, league, country.
- Match detail: scoreboard, cards/corners stats, and the live video via the provider's official player.
- Video plays through the source site's own stream player — no token extraction, no DRM bypass, no signed HLS handling.
- Works on desktop and iPad (mobile Safari). Pure static site, no server needed.

## How it works

- Fetches the public BetBy sports feed (`api-a-c7818b61-600.sptpub.com`) straight from the browser. The feed is public and returns CORS `*`.
- Strips all betting markets/odds. Only match data (teams, scores, stats, status) is shown.
- For live video, embeds the source's official player (`start3.sptpub.com/rindles.html`), which resolves the licensed stream itself. We never touch signed HLS URLs or session tokens.

## Run locally

No build step. Serve the folder:

```bash
python3 -m http.server 8765
```

Then open http://127.0.0.1:8765/

Opening `index.html` directly (`file://`) also works.

## Deploy (GitHub Pages)

1. Push the repo to GitHub.
2. Settings → Pages → Source: **Deploy from a branch** → `main` → `/ (root)`.

The whole site is a single static file: `index.html`.

## Notes

- Personal-use project. Data and video belong to their respective providers (Duel / BetBy / SportPlayer). Not affiliated.
- `server.py` is the legacy local Python version (optional, kept for reference). `index.html` is the current app.
