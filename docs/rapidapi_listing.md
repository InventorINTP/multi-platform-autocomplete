<!-- RapidAPI listing (spec 4, section 11). The long description below is copied verbatim. -->

## Listing metadata

- **API name (35자)**: `All-in-One Keyword Autocomplete API`
- **API slug/host 예**: `keyword-autocomplete-api` (RapidAPI가 `keyword-autocomplete-api.p.rapidapi.com`)
- **Short description (79자)**: `Google, YouTube, Pinterest & Amazon autocomplete keywords with questions & PAA.`
- **Category**: `SEO` (없으면 `Keywords`/`Marketing`)
- **Tags**: `keyword autocomplete, keyword suggestions, keyword research, google autocomplete, youtube keywords, pinterest keywords, amazon autocomplete, people also ask, long tail keywords, seo, content marketing`


## Long description

# All-in-One Keyword Autocomplete API

Bulk **keyword suggestions** from the search boxes of **Google, YouTube, Pinterest and Amazon** — with A–Z prefix/suffix expansion, question keywords (how, what, why, best, vs), People Also Ask and related searches. **No login, no API keys, no Google Ads token.**

**MCP-Ready** · pure HTTP async (no browser, one seed across 4 platforms in about 1–3 seconds). A fast, developer-friendly alternative to KeywordTool.io for long-tail keyword discovery.

## Endpoints
- `POST /v1/autocomplete` — seeds + platforms + expansion → one row per unique keyword with platforms, best rank, Google relevance, intent, question type and relative score
- `GET /v1/platforms` — supported platforms and Amazon marketplaces
- `GET /v1/usage` — monthly keyword usage
- `GET /v1/health`

## Example request

```http
POST /v1/autocomplete

{
  "seeds": ["ceramic mug"],
  "platforms": ["google", "youtube", "pinterest", "amazon"],
  "country": "US",
  "language": "en",
  "expansion": "standard",
  "include_related_searches": false,
  "max_results": 500
}
```

## Example response (excerpt)

```json
{
  "success": true,
  "data": {
    "rows": [{
      "keyword": "how to make ceramic mug",
      "type": "autocomplete",
      "platforms": ["google", "youtube", "pinterest"],
      "found_in_count": 3,
      "per_platform": {
        "google": {"best_rank": 2, "relevance": 850, "hits": 2, "best_query": "how to ceramic mug"},
        "youtube": {"best_rank": 1, "relevance": null, "hits": 1, "best_query": "how to ceramic mug"}
      },
      "is_question": true,
      "question_type": "how_to",
      "intent": "informational",
      "score": 87
    }],
    "summary": {"counts": {"unique_keywords": 438, "question_keywords": 112}}
  }
}
```

## Expansion options
- `seed_only` — seed keyword only
- `questions` — question/comparison prefixes (how to, what is, why, best, vs, …) in 10 languages
- `alphabet` — A–Z (+ optional 0–9) suffix/prefix expansion
- `standard` (default) — seed + questions + A–Z
- `full` — questions + A–Z + 0–9 + buyer modifiers (best, vs, for, near me, …)

## Plans
| Plan | Price | Keywords / month | Rate limit |
|---|---|---|---|
| Basic (Free) | $0 | 500 | 1 req/s |
| Pro | $19 / month | 25,000 | 3 req/s |
| Ultra | $79 / month | 150,000 | 10 req/s |

Quota is counted in **keyword rows returned** — filtered-out or failed queries are not counted. Related searches (People Also Ask) are charged per row.

## Endpoint descriptions

**엔드포인트별 문서 요약 (RapidAPI endpoint description)**

| Endpoint | Summary | Description |
|---|---|---|
| `POST /v1/autocomplete` | Bulk autocomplete keywords from 4 platforms | Body: `seeds` (1–50), `platforms` (google/youtube/pinterest/amazon), `country`, `language`, `expansion` (seed_only/questions/alphabet/standard/full), `include_related_searches` (bool), `max_results`, `only_questions`, `format` (json/csv). Returns rows + summary + usage. |
| `GET /v1/platforms` | Supported platforms & marketplaces | Static list of platforms, country/language hints and Amazon marketplace codes. |
| `GET /v1/usage` | Monthly usage | Returns plan, keywords used/limit/remaining, reset time. |
| `GET /v1/health` | Health check | No auth. |

**요금제(대시보드 설정)** — Basic: **$0**, 500키워드/월, 1 rps · Pro: **$19/월**, 25,000키워드/월, 3 rps · Ultra: **$79/월**, 150,000키워드/월, 10 rps.
