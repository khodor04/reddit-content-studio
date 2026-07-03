# Reddit Content Studio

Web app to find viral Reddit stories and generate short-form video scripts for TikTok, Instagram Reels, and YouTube Shorts.

## Features

**Viral Finder** — Scrapes trending Reddit posts, ranks by engagement + recency  
**Trend Radar** — Rising posts across Reddit right now  
**Idea Finder** — Search for product ideas, pain points, market gaps  
**Script Builder** — Auto-format posts + comments into TTS-ready video scripts  
**My Scripts** — Save and manage generated scripts  
**Content Calendar** — Plan 7-14 days of content by niche (relationships, drama, finance, etc.)

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run
python app.py
```

Opens at `http://localhost:5000`

Or double-click `start.bat` (Windows).

## How It Works

- Scrapes **old.reddit.com** using curl (no API key needed, works around rate limits)
- Parses HTML with regex, extracts posts + comments
- Calculates virality score: `(upvotes + comments×10) × decay_factor`
- Stores scripts + calendars in local SQLite database
- Generates video scripts with hooks, story, top comments, CTAs

## Tech Stack

- **Backend:** Flask (Python)
- **Frontend:** Vanilla HTML/CSS/JS
- **Data:** SQLite (local storage)
- **Scraping:** curl + HTML parsing

## Project Structure

```
Reddit Scraper/
├── app.py              # Flask routes
├── scraper.py          # Reddit data fetching
├── script_gen.py       # Video script formatter
├── calendar_gen.py     # Content calendar builder
├── database.py         # SQLite setup
├── templates/          # HTML pages
├── static/             # CSS + JS
├── requirements.txt
└── credentials.json    # (optional) future API use
```

## Subreddits Tracked

**Content:** AmItheAsshole, AITAH, tifu, TrueOffMyChest, confession, relationship_advice, pettyrevenge, ProRevenge, MaliciousCompliance, EntitledParents, raisedbynarcissists

**By Niche:**
- **Relationships:** AITA, relationship_advice, TrueOffMyChest
- **Drama:** pettyrevenge, ProRevenge, MaliciousCompliance
- **Family:** EntitledParents, raisedbynarcissists
- **Work:** antiwork, WorkReform, jobs
- **Finance:** personalfinance, povertyfinance, Frugal
- **Horror:** nosleep, LetsNotMeet, creepyencounters

## Idea Finder Search Patterns

- **Missing Tools** — "I wish there was" posts (unmet needs)
- **Expensive Alternatives** — "alternative to" + expensive/broken tools
- **Pain Points** — "struggling/tired/hate using" + problems
- **SaaS Ideas** — tool requests in entrepreneur communities

## Notes

- **No authentication required** — scrapes public Reddit only
- **Rate limits:** ~2s delay between subreddit fetches to be respectful
- **Local storage only** — all data saved to SQLite, nothing sent anywhere
- **Browser headers** — mimics Chrome to avoid Reddit blocks

## License

MIT — use freely, fork, modify, ship.
