# All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)

Get **keyword suggestions** from the search boxes of **Google, YouTube, Pinterest and Amazon** in one run — with **A–Z prefix/suffix expansion, question keywords (how, what, why, best, vs), People Also Ask and related searches**. No login, no API keys and **no Google Ads token** required.

Built for SEO consultants, content creators, Amazon/Etsy sellers, agencies and developers who used to pay for a keyword tool just to dump autocomplete ideas. This is a **MCP-Ready**, fast, clean **keyword autocomplete scraper** and **keyword research API** in one.

- ⚡ **Pure HTTP async — 1–3 seconds** — no browser overhead (no Playwright/Selenium); one seed across 4 platforms finishes in about 1–3 seconds
- ✅ **Google autocomplete** — with Google's own relevance score (`google:suggestrelevance`)
- ✅ **YouTube keyword suggestions** — titles, tutorials and video ideas
- ✅ **Pinterest keyword suggestions** — visual search trends for your niche
- ✅ **Amazon autocomplete** — 16 marketplaces (US, UK, DE, FR, IT, ES, JP, CA, AU, IN, …)
- ✅ **A–Z prefix/suffix expansion** (+ optional 0–9, suffix/prefix/both) and **question keywords** (how, what, why, when, where, who, which, best, vs, is, are, can…)
- ✅ **People Also Ask + Related searches** (optional, Google SERP) — $0.0005 per row
- ✅ **Cross-platform merge** — one row per unique keyword with every platform that suggested it, best rank, Google relevance, hits
- ✅ **Intent & question type** — `how_to`, `what_is`, `why`, `yes_no`, `commercial`, `transactional`, `local`, `informational`
- ✅ **Relative score (0–100)** — ranks keywords within your run
- ✅ **MCP-Ready** — tool schema in `docs/mcp.md`; call it from Claude, Cursor or any MCP client via Apify MCP, n8n or Make
- ✅ **JSON + CSV** output — ready for Google Sheets, n8n, Make, MCP or your own app

## What does this Actor return?

One dataset item per unique keyword:

| Field | Description |
|---|---|
| `keyword`, `normalized_keyword` | Suggested keyword |
| `type` | `autocomplete` \| `people_also_ask` \| `related_search` |
| `platforms` | Platforms that suggested it (`google`, `youtube`, `pinterest`, `amazon`) |
| `per_platform` | `{google:{best_rank, relevance, hits, best_query}, youtube:{...}, pinterest:{...}, amazon:{...}}` |
| `seed`, `expansion` | Seed keyword and the expansion that produced it (`seed`, `question_prefix:how to`, `alphabet_suffix:a`, …) |
| `is_question`, `question_type` | `how_to`, `what_is`, `why`, `when`, `where`, `who`, `which`, `yes_no`, `other_question` |
| `intent` | `informational`, `commercial`, `transactional`, `local`, `navigational`, `unknown` |
| `score` | Relative score 0–100 (highest raw score in the run = 100) |
| `word_count`, `char_count`, `country`, `language` | Basic metrics |

A `SUMMARY` record in the Key-Value Store lists counts, top keywords and top questions.

## How to use

1. Enter one or more **seed keywords** (e.g. `ceramic mug`, `skincare routine`).
2. Choose **platforms** — Google, YouTube, Pinterest, Amazon (all by default).
3. Choose **expansion** — `standard` (seed + question keywords + A–Z, default), `full` (+ 0–9 + modifiers), `questions`, `alphabet` or `seed_only`.
4. (Optional) Choose **questionPlatforms** — question keywords (how, what, why, best, vs) are added to Google and YouTube by default.
5. (Optional) Enable **People Also Ask + Related searches** for Google SERP extraction.
6. Run the Actor and open the **Dataset** tab — each row is one keyword.

### Example input

```json
{
  "seeds": ["ceramic mug"],
  "platforms": ["google", "youtube", "pinterest", "amazon"],
  "country": "US",
  "language": "en",
  "expansion": "standard",
  "expandPosition": "suffix",
  "questionPlatforms": ["google", "youtube"],
  "includeRelatedSearches": false,
  "maxResults": 500
}
```

### Example output (one dataset row)

```json
{
  "success": true,
  "keyword": "how to make ceramic mug",
  "type": "autocomplete",
  "platforms": ["google", "youtube", "pinterest"],
  "found_in_count": 3,
  "per_platform": {
    "google": {"best_rank": 2, "relevance": 850, "hits": 2, "best_query": "how to ceramic mug"},
    "youtube": {"best_rank": 1, "relevance": null, "hits": 1, "best_query": "how to ceramic mug"},
    "pinterest": {"best_rank": 4, "relevance": null, "hits": 1, "best_query": "ceramic mug how to"}
  },
  "seed": "ceramic mug",
  "expansion": "question_prefix:how to",
  "is_question": true,
  "question_type": "how_to",
  "intent": "informational",
  "score": 87,
  "country": "US",
  "language": "en"
}
```

Set `csv: true` to get `RESULTS.csv` in the run's Key-Value Store.

## Pricing (pay per event)

| Event | Price | When |
|---|---|---|
| Autocomplete keyword row | **$0.00035** / unique keyword | A keyword row is returned (from any platform, deduplicated) |
| People Also Ask / related search row | **$0.0005** / row | Only when *People Also Ask + Related searches* is enabled and rows are returned |

**No start fee.** 1,000 keywords ≈ **$0.35**. One seed across 4 platforms with A–Z + questions typically returns 150–400 keywords (≈ $0.05–$0.14). Filtered-out and failed queries are **not charged**.

## FAQ

**Do I need a Google Ads account or API key?** No. This Actor reads the public autocomplete (search suggestion) endpoints of Google, YouTube, Pinterest and Amazon — no login, no API keys, no Google Ads token.

**How fast is it?** It is pure HTTP (async, no browser) — one seed across Google, YouTube, Pinterest and Amazon with `standard` expansion finishes in about **1–3 seconds**. It does not use a headless browser, so there is no browser startup overhead.

**Is it MCP-Ready?** Yes — the tool schema is in `docs/mcp.md`, and you can run the Actor from any MCP client via Apify MCP, n8n or Make.

**What is the difference between this and Keyword Planner?** Keyword Planner gives search volume for a few keywords. This Actor gives you **thousands of long-tail keyword ideas** from four search boxes — great for content, YouTube titles, Pinterest boards and Amazon listings.

**Can I get question keywords?** Yes — `standard` expansion adds question and comparison prefixes (`how to`, `how`, `what is`, `what`, `why`, `when`, `where`, `who`, `which`, `is`, `are`, `can`, `does`, `do`, `should`, `best`, `vs`) to Google and YouTube by default (change with `questionPlatforms`) in English and other languages.

**What are People Also Ask and Related searches?** Optional Google SERP extraction of "People also ask" questions and "Related searches". It is best-effort — if Google blocks the request, the rest of the run still succeeds.

**How is the score calculated?** Each suggestion gets a score from its platform weight, position (rank) and Google's relevance value; the highest-scoring keyword in the run is normalized to 100.

**Can I export to CSV or Google Sheets?** Yes. Enable `csv: true` to get `RESULTS.csv`, or feed the JSON dataset into Google Sheets, n8n or Make.

**Is this a keyword research API?** Yes — run it via the Apify API, schedules, webhooks, n8n or MCP.

## Notes

- Only public search-suggestion data. No account data, no personal data.
- Results depend on the platform's suggestions for the selected country and language at run time.
- Use this Actor in line with the source platforms' terms.
