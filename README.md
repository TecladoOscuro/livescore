# Livescore

Lightweight live-scores web app. Shows live and upcoming soccer (and other sports) with scores, stats, and embedded live video. No accounts, no ads, no betting odds.

## Live site

https://tecladooscuro.github.io/livescore/

## Features

- Live + upcoming **soccer** by default, plus a curated set of popular sports (Basketball, Tennis, F1, Ice Hockey, MMA, Boxing, Golf, Cricket, Rugby, …).
- Reliable live status: matches are classified by the provider's `match_status`, not by which feed they appear in (so "Not started"/"Ended" are never shown as live).
- Clean match list: teams, league, kickoff time, live clock, score, winner highlight.
- Filters: search by team, live-only, league, country.
- Match detail: scoreboard, period scores, cards/corners stat bars, and the live video via the provider's official player.
- **Multi-source redundancy**: the data is fetched from several sites on the same platform; if one API host fails, the app transparently switches to the next (see below).
- Video plays through the source site's own stream player — no token extraction, no DRM bypass, no signed HLS handling.
- Works on desktop and iPad (mobile Safari). Pure static site, no server needed.

## How it works

- Fetches the public BetBy sports feed straight from the browser. The feed is public and returns CORS `*`.
- Strips all betting markets/odds. Only match data (teams, scores, stats, status) is shown.
- For live video, embeds the source's official player (`start3.sptpub.com/rindles.html`), which resolves the licensed stream itself. We never touch signed HLS URLs or session tokens.

## Data sources (redundancy)

The app runs on the shared sptpub/BetBy platform (cluster `c7818b61`). Event IDs and stream lists are shared across its brands, so several sites expose the same data through different API hosts. The app uses them in order as fallback if one host fails:

| Priority | Brand | API host |
| --- | --- | --- |
| 1 | Duel | `api-a-c7818b61-600.sptpub.com` |
| 2 | BC.Game | `api-k-c7818b61-623.sptpub.com` |
| 3 | SolCasino | `api-g-c7818b61-607.sptpub.com` |

Other brands on the same platform (same data, not used by default): JB, Hash.game, CoinPoker, PlayGlobal, Spartibet, RoxCasino, 4raBet, Roobet.

Note: stream *availability* is identical across brands (one shared data layer). The multi-host setup adds **redundancy**, not extra stream coverage — a match with no stream on Duel has no stream on the others either.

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
- For matches with no broadcast, the detail page links to YouTube/Twitch search as a manual fallback.
