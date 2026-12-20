# 구현 스펙 4 (v2) — All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)

> **제품 코드네임**: `keyword-autocomplete-all-in-one` (Apify slug) · **문서 버전**: v2 (2026-12-20 갱신 — 제미나이 시장 리서치 반영: **순수 HTTP 비동기 1~3초 완료** · A–Z 접두/접미 + 질문형(how/what/why/best/vs) · **MCP-Ready** · 가격대 조정)
> **제품 표기명(전체, 79자)**: `All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)` — README H1·문서 표기용
> **Apify Store title (51자)**: `All-in-One Keyword Autocomplete Scraper (MCP-Ready)`
> **Apify seoTitle (59자)**: `Keyword Autocomplete: Google · YouTube · Pinterest · Amazon`
> **목표**: **로그인·Google Ads 토큰 없이, 브라우저 오버헤드 없이(순수 HTTP 비동기, 1~3초 완료)** Google · YouTube · Pinterest · Amazon 검색창 자동완성을 **A–Z 접두/접미 + 질문형 키워드(how/what/why/best/vs) + (옵션) People Also Ask / 연관 검색어**로 대량 추출해 JSON/CSV로 돌려주는 **MCP-Ready** 유료 API. **KeywordTool.io 대체(자동완성 축)** 포지셔닝.
> **판매 채널**: ① Apify Store Actor (페이퍼트 `keyword-row` **$0.00035/키워드 = $0.35/1K**, `related-search-row` **$0.0005/행 = $0.50/1K**, 시작비 $0) ② RapidAPI (FastAPI, Free 500키워드 / Pro $19·25,000키워드 / Ultra $79·150,000키워드)
> **참고 리서치**: `work/glama-tools-research/후보-리서치-2026-12-20.md` + 2026-12-20 Apify Store API·공개 엔드포인트 라이브 실측(아래 1·4.3절) + 제미나이 시장 리서치(가격대·차별화 포인트)

---

## Apify Store 규격 점검 (2026-12-20, 공식 문서·Academy 기준)

| 항목 | Apify 규격 | 이 스펙 값 | 길이 |
|---|---|---|---|
| Actor **title** | 권장 40–50자, 60자 초과 시 검색 결과에서 잘림 | `All-in-One Keyword Autocomplete Scraper (MCP-Ready)` | **51자** ✓ |
| Actor **seoTitle** | 권장 40–50자, Google 표시 약 60자 | `Keyword Autocomplete: Google · YouTube · Pinterest · Amazon` | **59자** ✓ |
| **description** (Store 카드) | 최대 300자 | 10.1 값 | **233자** ✓ |
| **seoDescription** | 140–156자 권장 | 10.1 값 | **148자** ✓ |
| **categories** | 1–3개 | `["SEO_TOOLS", "MARKETING", "AI"]` | 3개 ✓ |
| **README** | 300자 이상 본문, H1·H2 권장 | 10.2 전문 | ✓ |
| 신규 공개 Actor | 2026-12-14부터 계정당 **월 5개** 상한 | 글로벌 툴 3종 = 슬롯 3개 사용 | — |

- 대표님 확정 전체 표기명(79자)은 60자를 넘으므로 **title(51자, MCP-Ready 표기) · seoTitle(59자, 플랫폼 4개 이름)** 로 분할하고, **README H1에는 전체 표기명을 그대로** 둔다. 플랫폼 4개 이름은 seoTitle·description·README H1·입력 라벨·FAQ에 모두 들어가 검색 인덱스 손실이 없다. **`MCP-Ready`는 title 첫머리 끝·description 첫머리·README에 명시**(제미나이 리서치 반영).

---

## 0. 클로드 전달용 프롬프트 (그대로 복붙)

```text
너는 글로벌 마켓플레이스(Apify Store + RapidAPI)에 출시할 유료 API 「All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)」를 새 Python 프로젝트로 구현하고 테스트해야 한다.
상세 스펙 문서: work/glama-tools-research/spec_4_multi_platform_autocomplete.md (이 문서 전체를 먼저 읽고 그대로 구현하라)

핵심 요구사항 요약:
1) 입력: seeds(1~50개), platforms(google/youtube/pinterest/amazon, 기본 4개 모두), country(ISO-2, 기본 US), language(기본 en),
   expansion(seed_only|questions|alphabet|standard|full, 기본 standard), expandPosition(suffix|prefix|both, 기본 suffix),
   questionPlatforms(기본 ["google","youtube"]), includeRelatedSearches(bool, 기본 false), maxResults, csv 등.
   순수 HTTP + asyncio 비동기(httpx AsyncClient, 브라우저/Playwright/Selenium 금지). 시드 1개·기본 standard 4플랫폼 실행이 약 1~3초에 끝나도록 호스트별 레이트리밋·동시성을 설계하라(5.1절).
   질문 접두어는 how/what/why/best/vs 포함(4.2절 en 17개). MCP-Ready: docs/mcp.md 툴 스키마(입력/출력 JSON 스키마)를 export하고 입력·출력 모델과 일치시켜라.
2) 출력(JSON, dataset 1행 = 중복 제거된 키워드 1개):
   keyword, normalized_keyword, type(autocomplete|people_also_ask|related_search), platforms[], found_in_count,
   per_platform{google:{best_rank,relevance,hits,best_query}, youtube:{...}, pinterest:{...}, amazon:{...}},
   seed, expansion, matched_queries[], is_question, question_type, intent, score(0~100 상대 점수),
   word_count, char_count, country, language. + Key-Value Store SUMMARY.
3) 수집원은 로그인·API키·Google Ads 토큰 없이 공개 자동완성 엔드포인트만 사용한다(4.3절의 URL·파라미터·헤더·응답 파싱을 그대로 구현):
   - Google: suggestqueries.google.com/complete/search?client=chrome&hl=&gl=&q= (google:suggestrelevance·suggesttype 메타 포함)
   - YouTube: suggestqueries.google.com/complete/search?client=firefox&ds=yt&hl=&gl=&q=
   - Pinterest: www.pinterest.com/resource/AdvancedTypeaheadResource/get/ (options.term, type=="query"만)
   - Amazon: completion.amazon.{tld}/api/2017/suggestions (marketplace host·mid·lop 표 사용, session-id/request-id 랜덤 파라미터 포함)
   - (옵션) includeRelatedSearches=true면 Google SERP HTML에서 People Also Ask(data-q)와 Related searches를 best-effort 파싱(실패는 비치명 warning).
4) 확장 계획(4.2절): 시드 + 질문 접두어(언어별 표, 기본 en — **how/what/why/best/vs 포함 17개**, 기본 google·youtube만) + A~Z 접미/접두(+옵션 0~9, expandPosition suffix|prefix|both) + 옵션 수정어(best/vs/for/…) + depth 2(상위 제안 재질의).
   호스트별 레이트리밋과 동시성 상한(토큰버킷·세마포어)을 지키고, 429를 받으면 rps를 절반으로 낮추는 적응형 감속(5.2)을 적용하라. 재시도는 429/5xx/소켓 타임아웃만(tenacity, 최대 3회).
5) 병합·분류(4.5절): 소문자/공백 정규화 기준 교차 플랫폼 중복 제거, 플랫폼별 best_rank·relevance·hits, 상대 점수(0~100) 공식, 질문 유형(how_to/what_is/why/when/where/who/yes_no/other_question)과 검색 의도(informational/commercial/transactional/local/navigational/unknown) 룰 분류.
6) 방어: 입력 검증(시드 1~50, 80자), SSRF 없는 정적 URL만 사용, RapidAPI X-RapidAPI-Proxy-Secret 상수시간 검증,
   X-RapidAPI-User 기준 월 "키워드 수" 쿼터(예약→실제 행 수 정산→차액 환불)와 rps 제한, 실패 시 환불, 429/에러 엔벨로프(3.4).
7) Apify Actor: pay-per-event `keyword-row` **$0.00035**(primary, type=="autocomplete" 행) + `related-search-row` **$0.0005**(PAA/related 행) — 가격 밴드 $0.35~$0.50/1K, **시작비 $0**.
   push한 행 수만큼 count 과금(charged_count 검사), charge limit 도달 시 skipped_charge_limit로 정상 종료, apify-default-dataset-item 합성 이벤트 제거.
8) 테스트: pytest. 확장 계획, 정규화·병합·점수·질문/의도 분류, 4개 플랫폼 응답 파서(fixture), SERP 파서(fixture), 캐시 키,
   1 rps/호스트 리미터(fake clock), FastAPI 인증·플랜 쿼터·환불·429·입력 422, Actor 로컬 PPE 테스트(ACTOR_TEST_PAY_PER_EVENT=true).
   실제 네트워크 호출 테스트는 RUN_LIVE_TESTS=1 뒤로 격리.
9) 문서: 이 문서 10~11절의 영문 Apify Store / RapidAPI 리스팅 카피를 그대로 .actor/README.md, docs/rapidapi_listing.md로 저장. MCP-Ready 툴 스키마(입력 seeds/platforms/expansion/questionPlatforms…, 출력 row 키)를 docs/mcp.md로 export하라.

산출물: 전체 코드, pyproject/requirements, Dockerfile, .env.example, scripts/smoke_live.py, docs/mcp.md(MCP-Ready 툴 스키마), 테스트 통과 요약.
모든 비밀/설정 값은 환경변수로. `pytest -q`가 네트워크 없이 통과하는 상태로 끝내라.
```

---

## 1. 시장 근거와 포지셔닝 (2026-12-20 Apify Store API 실측)

### 1.1 실측 수요

| 검색 키워드(Store API `search`) | 상위 액터 (u30 = 최근 30일 활성 사용자) | 합계/관찰 |
|---|---|---|
| `keyword autocomplete` / `autocomplete` | automation-lab/google-autocomplete-scraper **511** (total 1,478, runs 18,926) · tallyrake/youtube-autocomplete-scraper **99** ($0.0015/결과) · automation-lab/amazon-autocomplete-scraper **94** · memo23/tiktok-suggestions-scraper 69 · maximedupre/google-autocomplete-suggestions 46 · scrape.badger 27 · memo23/google-suggest-scraper 15 · aitorsm/keyword-fanout 15 | 단일 플랫폼(Google 511, YouTube 99, Amazon 94)이 전부. **4개 플랫폼 통합 액터 없음** |
| `keyword suggestions` | 위 Google 511 + s-r/google-keywords 195 + … | 통합형 미약 |
| 신생 통합형(2026-11~12 등록) | kadro/keyword-autocomplete-suggestions **u30 1** ($0.06~0.07/1k, 15 sources) · scrapemole/keyword-autocomplete-scraper **u30 1** ($0.50/1k query) · cetus/google-youtube-amazon-keyword-scraper **u30 0** ($1.05/1k) · searchapi/keyword-suggestions-scraper **u30 1** ($1.99/1k) · easyapi/keyword-suggestions-scraper **total 162, runs 4,079** ($2.99/1k) | 신생 통합형은 아직 u30 ≤1 → **선점 여지**. easyapi는 2025-01 등록·누적 162명으로 통합형 수요 자체는 존재 |
| `pinterest keyword` / `pinterest trends` | maximedupre/pinterest-keyword-scraper 23 · easyapi/pinterest-keyword-autocomplete-scraper 3 · pinterest-trends-scraper 194 | Pinterest 자동완성 단독 수요는 작지만 **통합 4종의 한 축**으로 쓰기 좋음 |

- **외부 가격 앵커(KeywordTool.io, 2026-12 공식)**: Free — Google 자동완성 750+ 제안/검색어(계정 불필요) · Starter **$68/월(연결제, 월결제 $88)** 50요청/일 · Growth $148($188) 100요청/일 · Scale $308($388) · Agency $628($788). 2026년 모든 유료 플랜에 웹+API+MCP 포함. **"월 $68~88부터 시작"이 우리 $19 RapidAPI Pro의 앵커**.
- 경쟁 단가: kadro $0.06~0.07/1k · scrapemole $0.50/1k query · cetus $1.05/1k · tallyrake $1.50/1k · searchapi $1.99/1k · easyapi $2.99/1k.
- **공백**: 상위 단일 플랫폼 액터의 제목·설명에는 다른 플랫폼 이름이 없다. "Google·YouTube·Pinterest·Amazon을 한 번에 + 질문형 + PAA + 로그인/Ads 토큰 불필요"를 제목·설명 정면에 박으면 유일하게 잡히는 통합 포지션.

### 1.2 차별화 7가지 (제미나이 시장 리서치 반영)

1. **All-in-One 4 플랫폼**: Google + YouTube + Pinterest + Amazon을 한 실행에서 같은 시드로 나란히.
2. **로그인·Google Ads 토큰 불필요**: KeywordTool.io·Keyword Planner 대체. 사용자 준비물 0.
3. **순수 HTTP 비동기 처리 — 브라우저 오버헤드 0, 1~3초 완료**: Playwright/Selenium/헤드리스 없이 httpx AsyncClient + asyncio로 질의를 병렬 실행. 시드 1개·standard·4플랫폼이 **약 1~3초**에 끝난다(5.1 레이턴시 예산).
4. **A–Z 접두/접미 + 질문형 확장**: `expandPosition`(suffix/prefix/both)로 A~Z(옵션 0~9), 질문·비교 접두어 **how/what/why/best/vs 포함 17개**(언어별 표, 기본 en) — 실제 검색창 자동완성 기반.
5. **옵션 People Also Ask / Related searches**: Google SERP에서 질문·연관 검색어를 best-effort 추출(실패해도 본문 정상).
6. **교차 플랫폼 병합·점수**: 한 키워드가 몇 개 플랫폼에서 제안됐는지, 플랫폼별 순위·Google relevance, 0~100 상대 점수, 질문 유형·검색 의도.
7. **MCP-Ready + JSON/CSV**: `docs/mcp.md` 툴 스키마(입력·출력) 제공, Apify MCP·n8n·Make에서 바로 호출, SUMMARY 레코드(상위 키워드·상위 질문), CSV 내보내기.

### 1.3 가격안

- Apify PPE **$0.00035/키워드 행**(primary, **$0.35/1K**) + **$0.0005/PAA·연관검색 행**(**$0.50/1K**), **시작비 $0** → 가격 밴드 **$0.35~$0.50 / 1K**(제미나이 리서치 기준). 시드 1개 × 4플랫폼 × standard(A–Z+질문) ≈ 150~400개 키워드 = **$0.05~$0.14**.
- RapidAPI: Basic Free 500키워드/월 · Pro **$19** 25,000키워드/월 · Ultra **$79** 150,000키워드/월.

---

## 2. 리포지토리 구조

```text
keyword-autocomplete-all-in-one/
├─ .actor/
│  ├─ actor.json
│  ├─ input_schema.json
│  ├─ dataset_schema.json
│  ├─ pay_per_event.json
│  └─ README.md                # 10.2 영문 README 그대로
├─ src/ac_core/
│  ├─ __init__.py
│  ├─ config.py                # pydantic-settings Settings
│  ├─ models.py                # Request/Options/Suggestion/KeywordRow/Summary (Pydantic v2)
│  ├─ errors.py                # ErrorCode enum + AppError
│  ├─ normalize.py             # 시드·키워드 검증/정규화, 도메인 없음(정적 URL만)
│  ├─ expansions.py            # 확장 계획(seed/questions/alphabet/modifiers/depth2) + 언어별 질문 접두어 표
│  ├─ intent.py                # question_type / intent 룰 분류
│  ├─ scoring.py               # 상대 점수 0~100 계산
│  ├─ cache.py                 # SQLite(WAL)/Redis/KVStore, TTL 7일, 키 설계
│  ├─ ratelimit.py             # 호스트별 토큰버킷·세마포어·서킷브레이커
│  ├─ http.py                  # httpx AsyncClient 팩토리, UA 로테이션, 재시도, 프록시
│  ├─ providers/
│  │  ├─ base.py               # Suggestion 데이터클래스 + AutocompleteProvider protocol
│  │  ├─ google.py             # Google Suggest (client=chrome)
│  │  ├─ youtube.py            # YouTube Suggest (ds=yt, client=firefox)
│  │  ├─ pinterest.py          # AdvancedTypeaheadResource
│  │  ├─ amazon.py             # completion.amazon API (marketplace 표)
│  │  └─ serp_related.py       # (옵션) Google SERP: People Also Ask + Related searches
│  ├─ merge.py                 # 교차 플랫폼 병합·dedupe·정렬
│  ├─ csv_export.py            # CSV 직렬화(UTF-8 BOM)
│  └─ pipeline.py              # 오케스트레이션
├─ app/
│  ├─ main.py                  # FastAPI + lifespan + 예외 핸들러
│  ├─ auth.py                  # RapidAPI 시크릿/플랜 (스펙 1과 동일 패턴)
│  ├─ quotas.py                # 월 "키워드 수" 쿼터 + rps
│  └─ routes.py                # /v1/autocomplete, /v1/platforms, /v1/usage, /v1/health
├─ actor_main.py
├─ scripts/
│  ├─ smoke_live.py            # RUN_LIVE_TESTS=1용 실호출 스모크
│  └─ export_openapi.py
├─ tests/                      # 9절
├─ Dockerfile
├─ pyproject.toml
├─ .env.example
└─ docs/
   ├─ rapidapi_listing.md    # 11절
   └─ mcp.md                 # MCP-Ready 툴 스키마 (입력·출력 JSON Schema)
```

의존성: `fastapi`, `uvicorn[standard]`, `pydantic>=2`, `pydantic-settings`, `httpx`, `tenacity`, `redis`(선택), `apify`, `pytest`, `pytest-asyncio`, `respx`.

---

## 3. 데이터 계약

### 3.1 Apify 입력 (`.actor/input_schema.json`)

| 필드 | 타입 | 기본 | 설명 |
|---|---|---|---|
| `seeds` | string[] (필수) | — | 시드 키워드 1~50개(각 1~80자) |
| `platforms` | enum[] | `["google","youtube","pinterest","amazon"]` | 허용값 `google`, `youtube`, `pinterest`, `amazon` |
| `country` | string | `"US"` | ISO 3166-1 alpha-2. Google/YouTube `gl`, Amazon 마켓플레이스 결정에 사용 |
| `language` | string | `"en"` | ISO 639-1 (`en`, `ko`, `es`, `de`, `fr`, `ja` …). 질문 접두어 표·`hl`·Amazon `lop`에 사용 |
| `expansion` | enum | `"standard"` | `seed_only` \| `questions` \| `alphabet` \| `standard`(시드+질문+A~Z) \| `full`(질문+A~Z+0~9+수정어) |
| `expandAlphabetDigits` | bool | `false` | `standard`/`alphabet`에 0~9 추가 |
| `expandPosition` | enum | `"suffix"` | `suffix`(seed+a) \| `prefix`(a+seed) \| `both` |
| `includeQuestions` | bool | `true` | 질문·비교 접두어 확장(언어별 표, en **17개** — how/what/why/best/vs 포함, 4.2) |
| `questionPlatforms` | enum[] | `["google","youtube"]` | 질문·비교 접두어를 적용할 플랫폼(기본 Google·YouTube만 — 1~3초 완료 목표) |
| `includeModifiers` | bool | `false` | `full`에서 상용 수정어(best, cheap, vs, for, with, without, near me, alternative, buy, top, review, price) |
| `customPrefixes` | string[] | `[]` | 최대 20개 사용자 접두어(예: `["best","how to"]`) |
| `includeRelatedSearches` | bool | `false` | Google SERP에서 People Also Ask + Related searches best-effort 추출(활성 시 `related-search-row` $0.0005/행 = $0.50/1K 과금) |
| `maxSuggestionsPerQuery` | int 1~20 | `10` | 질의 1회당 저장할 최대 제안 수 |
| `depth` | int 1~2 | `1` | 2면 1차 상위 `depthTopN`개 제안을 다시 질의 |
| `depthTopN` | int 1~10 | `5` | depth 2 재질의 대상 수 |
| `maxQueriesPerSeed` | int 10~200 | `80` | 시드 1개 × 플랫폼 1개당 최대 질의 수(상한 가드) |
| `maxResults` | int 1~10000 | `1000` | 최종 반환 행 수 상한 |
| `onlyQuestions` | bool | `false` | 질문형 키워드만 반환(필터된 행은 과금 없음) |
| `excludeKeywords` | string[] | `[]` | 포함 시 제외할 부분 문자열(소문자 비교) |
| `csv` | bool | `false` | Key-Value Store `RESULTS.csv` 저장 |
| `proxyConfiguration` | object | `{useApifyProxy: false}` | 기본 미사용. SERP(옵션) 또는 차단 시에만 권장 |

```json
{
  "title": "Keyword Autocomplete Scraper — Google, YouTube, Pinterest, Amazon",
  "type": "object",
  "schemaVersion": 1,
  "properties": {
    "seeds": {
      "title": "Seed keywords (Google · YouTube · Pinterest · Amazon autocomplete)",
      "type": "array", "editor": "stringList", "minItems": 1, "maxItems": 50,
      "description": "One or more seed keywords. Suggestions are expanded with A-Z, question words and optional modifiers across the selected platforms.",
      "placeholderValue": "ceramic mug"
    },
    "platforms": {
      "title": "Platforms", "type": "array", "editor": "select",
      "default": ["google", "youtube", "pinterest", "amazon"],
      "items": {"type": "string", "enum": ["google", "youtube", "pinterest", "amazon"]},
      "description": "Search-box autocomplete sources to query. No login, no API keys, no Google Ads token."
    },
    "country": {"title": "Country (ISO code, e.g. US, GB, KR)", "type": "string", "default": "US", "editor": "textfield"},
    "language": {"title": "Language (ISO code, e.g. en, es, ko)", "type": "string", "default": "en", "editor": "textfield"},
    "expansion": {
      "title": "Expansion", "type": "string", "default": "standard", "editor": "select",
      "enum": ["seed_only", "questions", "alphabet", "standard", "full"],
      "description": "seed_only = seed only · questions = seed + question prefixes · alphabet = seed + A-Z · standard = seed + questions + A-Z · full = questions + A-Z + digits + modifiers."
    },
    "expandAlphabetDigits": {"title": "Add 0-9 expansion", "type": "boolean", "default": false},
    "expandPosition": {"title": "Alphabet position", "type": "string", "default": "suffix", "editor": "select",
      "enum": ["suffix", "prefix", "both"]},
    "includeQuestions": {"title": "Include question keywords (how, what, why, best, vs…)", "type": "boolean", "default": true},
    "questionPlatforms": {
      "title": "Platforms for question keywords", "type": "array", "editor": "select",
      "default": ["google", "youtube"],
      "items": {"type": "string", "enum": ["google", "youtube", "pinterest", "amazon"]},
      "description": "Which platforms get how/what/why/best/vs question prefixes. Default Google + YouTube so a single-seed run finishes in 1–3 seconds."
    },
    "includeModifiers": {"title": "Include buyer modifiers (best, vs, for…)", "type": "boolean", "default": false},
    "customPrefixes": {"title": "Custom prefixes (max 20)", "type": "array", "editor": "stringList", "maxItems": 20},
    "includeRelatedSearches": {
      "title": "People Also Ask + Related searches (Google SERP) +$0.0005/row", "type": "boolean", "default": false,
      "description": "Best-effort parse of Google People Also Ask questions and Related searches for each seed. Non-fatal if blocked."
    },
    "maxSuggestionsPerQuery": {"title": "Max suggestions per query", "type": "integer", "default": 10, "minimum": 1, "maximum": 20},
    "depth": {"title": "Expansion depth (1-2)", "type": "integer", "default": 1, "minimum": 1, "maximum": 2},
    "depthTopN": {"title": "Top N suggestions to re-query at depth 2", "type": "integer", "default": 5, "minimum": 1, "maximum": 10},
    "maxQueriesPerSeed": {"title": "Max queries per seed per platform", "type": "integer", "default": 80, "minimum": 10, "maximum": 200},
    "maxResults": {"title": "Max keyword rows", "type": "integer", "default": 1000, "minimum": 1, "maximum": 10000},
    "onlyQuestions": {"title": "Only question keywords", "type": "boolean", "default": false},
    "excludeKeywords": {"title": "Exclude keywords containing", "type": "array", "editor": "stringList"},
    "csv": {"title": "Save RESULTS.csv to Key-Value Store", "type": "boolean", "default": false},
    "proxyConfiguration": {"title": "Proxy configuration (optional)", "type": "object", "editor": "proxyConfiguration",
      "default": {"useApifyProxy": false}}
  },
  "required": ["seeds"]
}
```

### 3.2 Apify 출력 (dataset 1행 = 중복 제거된 키워드 1개)

**자동완성 행 예시 (`type: "autocomplete"`)**:

```json
{
  "success": true,
  "keyword": "how to make ceramic mug",
  "normalized_keyword": "how to make ceramic mug",
  "type": "autocomplete",
  "platforms": ["google", "youtube", "pinterest"],
  "found_in_count": 3,
  "per_platform": {
    "google":    {"best_rank": 2, "relevance": 850, "hits": 2, "best_query": "how to ceramic mug"},
    "youtube":   {"best_rank": 1, "relevance": null, "hits": 1, "best_query": "how to ceramic mug"},
    "pinterest": {"best_rank": 4, "relevance": null, "hits": 1, "best_query": "ceramic mug how to"}
  },
  "seed": "ceramic mug",
  "expansion": "question_prefix:how to",
  "matched_queries": ["how to ceramic mug", "ceramic mug how to"],
  "is_question": true,
  "question_type": "how_to",
  "intent": "informational",
  "score": 87,
  "word_count": 5,
  "char_count": 20,
  "country": "US",
  "language": "en"
}
```

**PAA / 연관 검색 행 예시 (`type: "people_also_ask"` | `"related_search"`)**:

```json
{
  "success": true,
  "keyword": "how long do ceramic mugs last",
  "normalized_keyword": "how long do ceramic mugs last",
  "type": "people_also_ask",
  "platforms": ["google"],
  "found_in_count": 1,
  "per_platform": {"google": {"best_rank": 1, "relevance": null, "hits": 1, "best_query": "ceramic mug"}},
  "seed": "ceramic mug",
  "expansion": "serp:people_also_ask",
  "matched_queries": ["ceramic mug"],
  "is_question": true,
  "question_type": "how_to",
  "intent": "informational",
  "score": 40,
  "word_count": 6,
  "char_count": 24,
  "country": "US",
  "language": "en"
}
```

**필드 규칙**

| 필드 | 규칙 |
|---|---|
| `keyword` | 첫 등장 원형(공백 정리, NFC) |
| `normalized_keyword` | 소문자 + 연속 공백 1개 + NFC. 중복 제거 키 |
| `type` | `autocomplete` \| `people_also_ask` \| `related_search` |
| `platforms` | 이 키워드를 제안한 플랫폼(고정 순서: google, youtube, pinterest, amazon) |
| `per_platform[platform]` | `best_rank`(1부터 최소 순위), `relevance`(Google `google:suggestrelevance` 최댓값, 없으면 null), `hits`(이 키워드를 내준 질의 수), `best_query`(최소 순위를 내준 질의) |
| `seed` | 이 키워드를 찾은 시드(원형). depth 2면 최초 시드 |
| `expansion` | `seed` \| `alphabet_suffix:{c}` \| `alphabet_prefix:{c}` \| `question_prefix:{w}` \| `modifier_prefix:{w}` \| `depth2` \| `serp:people_also_ask` \| `serp:related_search` — 키워드를 **가장 먼저** 내준(첫 등장) 확장 유형 |
| `matched_queries` | 이 키워드를 내준 질의어 목록(최대 10개, 중복 제거) |
| `is_question` | `question_type != null` |
| `question_type` | `how_to` \| `what_is` \| `why` \| `when` \| `where` \| `who` \| `which` \| `yes_no` \| `other_question` \| null (4.5b) |
| `intent` | `informational` \| `commercial` \| `transactional` \| `local` \| `navigational` \| `unknown` (4.5b) |
| `score` | 0~100 상대 점수(4.5c 공식). run 내 최고 원점수가 100 |
| `word_count` / `char_count` | 공백 분리 단어 수 / 문자 수(`keyword`) |
| `country` / `language` | 요청 값 |

**SUMMARY (Key-Value Store `SUMMARY`, dataset 아님)**:

```json
{
  "success": true,
  "seeds": ["ceramic mug"],
  "platforms": ["google", "youtube", "pinterest", "amazon"],
  "country": "US", "language": "en", "expansion": "standard",
  "counts": {
    "queries_planned": 142, "queries_executed": 142, "queries_with_results": 117,
    "raw_suggestions": 612, "unique_keywords": 438, "question_keywords": 112,
    "by_platform": {"google": 380, "youtube": 290, "pinterest": 210, "amazon": 150},
    "by_type": {"autocomplete": 420, "people_also_ask": 12, "related_search": 6}
  },
  "top_keywords": ["ceramic mug ideas", "ceramic mug painting", "..."],
  "top_questions": ["how to make ceramic mug", "what is ceramic mug made of", "..."],
  "warnings": []
}
```

- `warnings` 예: `AMAZON_MARKETPLACE_UNAVAILABLE:KR`, `AMAZON_MARKETPLACE_EMPTY:GB`, `UPSTREAM_BLOCKED:google`, `SERP_BLOCKED`, `SERP_PARSE_EMPTY`, `TRUNCATED_MAX_RESULTS`, `QUERY_CAP_REACHED:ceramic mug:google`.
- `csv: true`면 KV Store `RESULTS.csv`(UTF-8 BOM). 컬럼: `keyword,type,platforms,found_in_count,best_platform,best_rank,relevance,seed,expansion,is_question,question_type,intent,score,word_count,char_count,country,language`.

### 3.3 RapidAPI 엔드포인트

| 엔드포인트 | 본문(요약) | 응답 |
|---|---|---|
| `POST /v1/autocomplete` | `{"seeds":["ceramic mug"],"platforms":["google","youtube","pinterest","amazon"],"country":"US","language":"en","expansion":"standard","include_related_searches":false,"max_results":500,"only_questions":false,"format":"json"}` | `{success, data:{rows:[…3.2], summary:{…}}, request_id, usage}` |
| `GET /v1/platforms` | — | `{platforms:[{id,label,country_support:{linked_to:"country", amazon_marketplaces:{...}}}]}` (정적 메타) |
| `GET /v1/usage` | — | `{plan, keywords_used, keywords_limit, keywords_remaining, reset_at}` |
| `GET /v1/health` | — | `{status:"ok", version}` (인증 없음) |

- `format: "csv"`: `Content-Type: text/csv; charset=utf-8-sig`(BOM)로 `RESULTS.csv`와 동일 컬럼 스트리밍.
- 에러 엔벨로프(스펙 1과 동일): `{"success": false, "request_id": "req_...", "error": {"code", "message", "retryable", "retry_after"}}`.

### 3.4 에러 코드표

| code | HTTP | 과금 | retryable | 설명 |
|---|---|---|---|---|
| `INVALID_SEEDS` / `TOO_MANY_SEEDS` | 422 | X | false | 빈 배열·1~50개 위반·모두 무효 |
| `INVALID_REQUEST` | 422 | X | false | 파라미터·limit·enum 오류 |
| `UNSUPPORTED_PLATFORM` | 422 | X | false | `platforms`에 허용 외 값 |
| `UNSUPPORTED_COUNTRY` / `UNSUPPORTED_LANGUAGE` | 422 | X | false | ISO 형식 오류(예: country 2자리 아님) |
| `RATE_LIMITED` | 429 | X | true | 사용자 rps 초과(`retry_after: 1`) |
| `QUOTA_EXCEEDED` | 429 | X | false | 월 키워드 쿼터 소진 |
| `UPSTREAM_BLOCKED` | 502 | X | true | 플랫폼 403/429/캡차(재시도 후) — 4개 플랫폼 전부 실패 시 |
| `UPSTREAM_TIMEOUT` | 504 | X | true | 업스트림 타임아웃(전부 실패 시) |
| `PROVIDER_PARSE_ERROR` | 502 | X | true | 응답 형식 파싱 실패(전부 실패 시) |
| `NO_RESULTS` | 200 | X | false | 정상 응답이나 행 0개 → `warnings:["NO_RESULTS"]` |
| `REQUEST_TIMEOUT` | 504 | X | true | 전체 타임아웃 |
| `INTERNAL` | 500 | X | true | 내부 오류 |

- **부분 실패 원칙**: 선택한 플랫폼 중 일부만 실패하면 성공 행 + `summary.warnings`(`UPSTREAM_BLOCKED:amazon` 등)로 200 반환. **모든 플랫폼이 실패**했을 때만 에러 코드를 반환.
- `AMAZON_MARKETPLACE_UNAVAILABLE:{country}`·`AMAZON_MARKETPLACE_EMPTY:{country}`·`SERP_BLOCKED`·`SERP_PARSE_EMPTY`·`TRUNCATED_MAX_RESULTS`·`QUERY_CAP_REACHED:{seed}:{platform}`은 warning(비치명).

---

## 4. 처리 파이프라인 상세

`pipeline.run(opts) -> RunResult(rows, summary, csv)`:
**입력 검증 → 확장 계획 → (캐시 조회) → 플랫폼별 질의 → (옵션 SERP) → 병합·분류·점수 → 필터·정렬·컷 → SUMMARY·CSV → 출력**.

### 4.1 입력 검증 · 정규화 (`normalize.py`)

- 시드: 앞뒤 공백 제거, 연속 공백 1개, 양끝 따옴표 제거, 제어문자(`\x00-\x1f\x7f`) 무효, NFC, 1~80자. 소문자 기준 중복 제거(첫 항목 유지).
- 유효 시드 ≤ 50 (초과 → 422 `TOO_MANY_SEEDS`, 잘라서 처리하지 않음). 전부 무효 → 422 `INVALID_SEEDS`.
- `country`: 2자 영문 대문자로 정규화(아니면 422 `UNSUPPORTED_COUNTRY`). `language`: 2~5자 소문자(예: `zh-cn` → `zh-CN`), 422 `UNSUPPORTED_LANGUAGE`.
- `platforms`: 중복 제거·소문자화, 허용 외 → 422 `UNSUPPORTED_PLATFORM`, 빈 값 → 기본 4개.
- 키워드 필터 적용 후 결과 행이 `maxResults`를 넘으면 `score` 내림차순 → `found_in_count` 내림차순 → `keyword` 사전순으로 컷하고 `TRUNCATED_MAX_RESULTS` warning.

### 4.2 확장 계획 (`expansions.py`)

각 시드 × 플랫폼에 대해 질의 목록(순서 보존)을 만든다. 각 질의는 `(query, expansion_type)`.

1. **시드 질의**: `seed` (expansion `seed`).
2. **질문·비교 접두어** (`includeQuestions` 또는 `expansion in {questions, standard, full}`) — **`questionPlatforms`(기본 `["google","youtube"]`)** 플랫폼에만 적용(나머지 플랫폼은 시드+알파벳만). 언어별 표(없으면 `en`). 각 접두어 `w` → 질의 `"{w} {seed}"`, expansion `question_prefix:{w}`:
   - `en`: `how to`, `how`, `what is`, `what`, `why`, `when`, `where`, `who`, `which`, `is`, `are`, `can`, `does`, `do`, `should`, `best`, `vs` → 질문·비교 접두어 **17개**(how/what/why/best/vs 포함).
   - `es`: `cómo`, `como`, `qué`, `que`, `por qué`, `cuándo`, `dónde`, `quién`, `cuál`, `es`, `son`, `puedo`
   - `de`: `wie`, `was`, `warum`, `wann`, `wo`, `wer`, `welche`, `ist`, `sind`, `kann`
   - `fr`: `comment`, `quoi`, `pourquoi`, `quand`, `où`, `qui`, `quel`, `est`, `sont`, `peut`
   - `pt`: `como`, `o que`, `por que`, `quando`, `onde`, `quem`, `qual`, `é`, `são`
   - `it`: `come`, `cosa`, `perché`, `quando`, `dove`, `chi`, `quale`, `è`
   - `ja`: `どうやって`, `なぜ`, `何`, `いつ`, `どこ`, `誰`, `どれ`
   - `ko`: `어떻게`, `왜`, `뭐`, `무엇`, `언제`, `어디`, `누구`, `어떤`
   - `nl`: `hoe`, `wat`, `waarom`, `wanneer`, `waar`, `wie`, `welke`
   - `id`: `bagaimana`, `apa`, `mengapa`, `kapan`, `di mana`, `siapa`
   - 최대 20개(표가 20개 초과면 앞 20개).
3. **알파벳 확장** (`expansion in {alphabet, standard, full}`):
   - `expandPosition`에 따라 접미어 `"{seed} {c}"`(suffix) / 접두어 `"{c} {seed}"`(prefix) / 둘 다. 문자: `a`~`z` (26개) + `expandAlphabetDigits`면 `0`~`9` (10개). expansion `alphabet_suffix:{c}` / `alphabet_prefix:{c}`.
4. **수정어** (`includeModifiers` 또는 `expansion == full`) — 기본 표: `best`, `cheap`, `vs`, `for`, `with`, `without`, `near me`, `alternative`, `buy`, `top`, `review`, `price` → `"{w} {seed}"` expansion `modifier_prefix:{w}`.
5. **커스텀 접두어** (`customPrefixes`, 최대 20) → `"{w} {seed}"` expansion `custom_prefix:{w}`.
6. **상한**: 시드 × 플랫폼당 질의 수가 `maxQueriesPerSeed`(기본 80)를 넘으면 **시드 → 질문 → 알파벳 → 수정어 → 커스텀** 순으로 잘라내고 `QUERY_CAP_REACHED:{seed}:{platform}` warning.
   - `standard` 기본 질의 수 = Google/YouTube: 1(시드) + 17(질문) + 26(A~Z) = **44개/시드/플랫폼**, Pinterest/Amazon: 1 + 26 = **27개/시드/플랫폼** → 4플랫폼 합계 **142회**.
   - `full`(수정어·custom 없음) = Google/YouTube 44 + 10(0~9) + 12(수정어) = **66** / Pinterest·Amazon 27 + 10 + 12 = **49** → 합계 230회.
7. **중복 질의 제거**: 같은 `(platform, query.lower())`는 1회만.
8. **depth 2** (`depth == 2`): 1차로 시드 질의를 실행한 뒤 플랫폼별 상위 `depthTopN`개의 제안을 `{suggestion}` 질의로 추가(expansion `depth2`). depth 2 질의도 `maxQueriesPerSeed` 상한에 포함.

### 4.3 플랫폼 프로바이더 (`providers/`) — 2026-12-20 라이브 실측 기준

공통: **브라우저 오버헤드 0 — 순수 HTTP + asyncio 비동기**(Playwright/Selenium/헤드리스 미사용). `httpx.AsyncClient(http2=True, timeout=10.0, follow_redirects=False)` 하나를 공유해 질의를 병렬 실행한다. 데스크톱 Chrome UA 로테이션(3~5개), `Accept-Language: {language}-{COUNTRY}, {language};q=0.9`, `Accept: */*`. 응답 크기 상한 2MB. JSON 파싱 실패·스키마 불일치 → `ProviderParseError`. HTTP 429/5xx/소켓 오류만 tenacity 재시도(초기 0.8s, ×2, 3회, jitter). 403/캡차 → 해당 질의 `blocked` 표시(플랫폼 단위 연속 5회 차단 시 서킷브레이커 60초).

**성능 목표(시드 1개·standard·4플랫폼, 142질의)**: Google 44÷15 rps ≈ 2.9s · YouTube 44÷15 ≈ 2.9s · Pinterest 27÷10 ≈ 2.7s · Amazon 27÷12 ≈ 2.3s가 병렬로 돌아 **약 1~3초에 완료**. 단일 시드 `seed_only`는 0.3~0.8초, 다중 시드·`full`·depth 2는 선형 이상으로 늘어난다(시드 병렬 실행 포함).

#### (1) Google (`providers/google.py`)
- URL: `https://suggestqueries.google.com/complete/search`
- params: `client=chrome`, `hl={language}`, `gl={country.lower()}`, `q={query}`
- 실측 응답(2026-12-20, `q=ceramic mug`, `hl=en`, `gl=us`): JSON 배열, 15개 제안.
  ```json
  ["ceramic mug",
   ["ceramic mugs","ceramic mug with lid","..."],
   ["","","",""],
   {"google:clientdata":{"bpc":false,"tlw":false,"pre":0,"phi":0},
    "google:suggestsubtypes":[[512],...],
    "google:verbatimrelevance":1300,
    "google:suggesttype":["QUERY","QUERY","..."],
    "google:suggestrelevance":[1250,850,601,600,560,...]}]
  ```
- 파싱: `j[1]` 문자열 목록(앞 `maxSuggestionsPerQuery`개), `j[4]["google:suggestrelevance"]` 같은 인덱스의 정수(없으면 null), `j[4]["google:suggesttype"]`(참고: `"QUERY"`가 아닌 항목이 있으면 제외하라는 필터는 두지 않되 `type`만 보존). 응답이 JSONP(`window.google.ac.h(...)`)면 괄호 안 JSON을 추출하는 폴백 파서를 둔다.
- 반환 `Suggestion(text, rank(1..), relevance, platform="google", query, expansion)`.

#### (2) YouTube (`providers/youtube.py`)
- URL: `https://suggestqueries.google.com/complete/search`
- params: `client=firefox`, `ds=yt`, `hl={language}`, `gl={country.lower()}`, `q={query}`
- 실측 응답: `["ceramic mug",["ceramic mug","ceramic mug making","ceramic mug tutorial",...],[],{"google:suggestsubtypes":[[512],...]}]` (10개).
- 파싱: `j[1]` 목록. relevance 없음(null). JSONP 폴백(`client=youtube` 응답 `window.google.ac.h([...])`)은 `j[1][i][0]`에서 텍스트 추출.

#### (3) Pinterest (`providers/pinterest.py`)
- URL: `https://www.pinterest.com/resource/AdvancedTypeaheadResource/get/`
- params: `source_url=/search/pins/?q={urlencoded query}`, `data={"options":{"term":"{query}"},"context":{}}`(컴팩트 JSON, urlencode), `_={epoch_ms}`
- headers: `Accept: application/json`, `X-Requested-With: XMLHttpRequest`, `X-Pinterest-AppState: active`, `x-pinterest-pws-handler: www/index.js`
- 실측 응답(`term="home decor"`, 2026-12-20): `resource_response.data.items[]` 12개, 예:
  `{"query":"home decor ideas","type":"query","id":"ac_...","url":"/search/pins/?q=home+decor+ideas&rs=ac&len=10&source_id=...","label":"home decor ideas","resultIndex":0}`
- 파싱: `items[]`에서 **`type == "query"`만** 채택(`type == "user"`는 제외), 텍스트=`query`(없으면 `label`). `resource_response.error`가 있으면 상태코드(`http_status`)로 매핑(400 파라미터 오류는 `ProviderParseError`, 429/403은 `blocked`).
- 주의: `autocomplete_request_surface`는 넣지 않는다(실측: 없이 정상 동작, 숫자 외 값은 400).

#### (4) Amazon (`providers/amazon.py`)
- 마켓플레이스 표(국가 → host, mid, lop). 표에 없는 국가는 Amazon만 건너뛰고 warning `AMAZON_MARKETPLACE_UNAVAILABLE:{country}`:

| country | host | mid | lop |
|---|---|---|---|
| US | completion.amazon.com | ATVPDKIKX0DER | en_US |
| CA | completion.amazon.ca | A2EUQ1WTGCTBG2 | en_CA |
| MX | completion.amazon.com.mx | A1AM78C64UM0Y8 | es_MX |
| BR | completion.amazon.com.br | A2Q3Y263D00KWC | pt_BR |
| GB | completion.amazon.co.uk | A1F83G8C2ARO7P | en_GB |
| DE | completion.amazon.de | A1PA6795UKMFR9 | de_DE |
| FR | completion.amazon.fr | A13V1IB3VIYZZH | fr_FR |
| IT | completion.amazon.it | APJ6JRA9NG5V4 | it_IT |
| ES | completion.amazon.es | A1RKKUPIHCS9HS | es_ES |
| NL | completion.amazon.nl | A1805IZSGTT6HS | nl_NL |
| SE | completion.amazon.se | A2NODRKZP88ZB9 | sv_SE |
| PL | completion.amazon.pl | A1C3SOZRARQ6R3 | pl_PL |
| JP | completion.amazon.co.jp | A1VC38T7YXB528 | ja_JP |
| IN | completion.amazon.in | A21TJRUUN4KGV | en_IN |
| AU | completion.amazon.com.au | A39IBJ37TRP1C6 | en_AU |
| SG | completion.amazon.sg | A19VAU5U5O7RUS | en_SG |

- URL: `https://{host}/api/2017/suggestions`
- params(실측 2026-12-20: US·GB·DE 정상 반환): `limit=11`, `prefix={query}`, `suggestion-type=KEYWORD`, `page-type=Gateway`, `alias=aps`, `site-variant=desktop`, `version=3`, `event=onKeyPress`, `wc=`, `lop={lop}`, `avg-ks-time=71`, `fb=1`, `plain-mid=1`, `client-info=amazon-search-ui`, `mid={mid}`, `b2b=0`, `fresh=0`, `ks=71`, `session-id={random 3-7-7 digits e.g. 123-4567890-1234567}`, `request-id={random 12 alnum}`, `customer-id=`
  - **중요**: `session-id`·`request-id`가 없으면 EU 마켓플레이스(co.uk/de)가 빈 배열을 반환했다. 질의마다(또는 세션마다) 랜덤 생성해 넣는다.
- 응답 예: `{"alias":"aps","prefix":"ceramic mug","suggestions":[{"suggType":"KeywordSuggestion","type":"KEYWORD","value":"ceramic mug",...}, ...]}`
- 파싱: `suggestions[].value`(앞 `maxSuggestionsPerQuery`개, `limit`은 11 고정). `suggestions`가 비면 빈 결과(+필요 시 warning `AMAZON_MARKETPLACE_EMPTY:{country}`, 시드 단위 dedupe).

#### (5) Google SERP People Also Ask + Related searches (`providers/serp_related.py`, 옵션)
- 조건: `includeRelatedSearches=true`. 시드 1개당 1회.
- URL: `https://www.google.com/search?q={urlencoded seed}&hl={language}&gl={country.lower()}&num=10&pws=0`
- headers: 데스크톱 Chrome UA, `Accept-Language`, `Accept: text/html`, 쿠키 `CONSENT=YES+` (또는 `SOCS=...`), `proxyConfiguration` 있으면 프록시 사용.
- 파싱(HTMLParser/정규식, Google은 마크업이 수시 변경됨 → **방어적**):
  - **People Also Ask**: `data-q="{question}"` 속성 값(HTML 엔티티 해제, 중복 제거, 최대 20). 보조: `role="button"` 내부 질문 텍스트 휴리스틱은 쓰지 않는다(오탐 위험).
  - **Related searches**: 페이지에 `Related searches` 또는 `연관 검색어` 문자열이 있는 블록 뒤의 `/search?q=` 링크들의 `q` 파라미터(최대 20, 중복 제거). 정규식으로 `<a[^>]+href="/search\?[^"]*?q=([^"&]+)` 추출 후 unquote.
  - `consent.google.com` 리다이렉트/동의 페이지 · HTTP 429 · `sorry/index` 캡차 → `SERP_BLOCKED` warning(비치명, 크레딧/과금 없음).
  - 파싱 결과 0건 → `SERP_PARSE_EMPTY` warning(비치명).
- 결과 행: `type: "people_also_ask"` 또는 `"related_search"`, `platforms:["google"]`, `expansion: "serp:people_also_ask" | "serp:related_search"`, `per_platform.google.best_rank`=1..n(문서 순), `score` = 40 고정(상대 점수 계산에서 제외) — 또는 다른 행의 max_raw 기준으로 정규화하지 않고 고정 40. **정렬**: type 우선순위 `autocomplete` → `people_also_ask` → `related_search` 아님 — 최종 정렬은 `score` 내림차순 → `found_in_count` 내림차순 → `keyword` 사전순.

### 4.4 병합 · 중복 제거 (`merge.py`)

- 원시 히트: `(platform, query, expansion_type, rank, text, relevance)`.
- 키: `normalized = NFC(text.strip()).lower()` + 공백 1개. 빈 문자열·1자 이하·80자 초과는 버린다.
- `per_platform[platform]`: `best_rank` = 최소 rank, `relevance` = 최대 relevance(없으면 null), `hits` = 서로 다른 query 수, `best_query` = 최소 rank를 낸 query(동률이면 먼저 나온 query).
- `platforms` = 키에 있는 플랫폼을 고정 순서 `google, youtube, pinterest, amazon`으로.
- `seed`·`expansion`·`matched_queries`: **첫 등장 히트**의 seed/expansion 유지; `matched_queries`는 모든 히트의 query를 등장순으로 최대 10개.
- `keyword` = 첫 등장 원형 텍스트(공백 정리).
- 필터: `excludeKeywords` 부분 문자열(소문자) 제외, `onlyQuestions`면 `is_question==false` 제외, `min/max length`(2~80자 기본).
- PAA/related 행은 자동완성과 같은 정규화 키가 이미 있으면 **자동완성 행을 우선**하고 PAA/related 행은 버린다(중복 제거).

### 4.5 분류 · 점수 (`intent.py`, `scoring.py`)

**(a) 질문 유형 (`question_type`)** — 소문자 키워드 기준, 우선순위 순:
1. `how_to`: `^how\b` 또는 `^how to\b` 또는 한국어 `어떻게`·`방법` 포함
2. `what_is`: `^what\b`/`^which\b`/`^what's\b`/`무엇|뭐` 포함
3. `why`: `^why\b`/`왜`
4. `when`: `^when\b`/`언제`
5. `where`: `^where\b`/`어디`
6. `who`: `^who\b`/`누구`
7. `yes_no`: `^(is|are|can|could|do|does|did|will|would|should|have|has|am)\b` 또는 `?`로 끝남(`?`만 붙은 명사구는 `other_question`) — `?`로 끝나면 위 1~6 미해당 시 `other_question`.
8. 그 외 `null`.
- 다국어 접두어는 4.2 질문 표의 단어(es/de/fr/…)도 동일하게 매핑(how_to/what_is/why/when/where/who/which/yes_no).
- `is_question` = `question_type is not null`.

**(b) 검색 의도 (`intent`)** — 우선순위 순(첫 매치):
1. `transactional`: 단어 포함 `buy`, `price`, `cheap`, `sale`, `coupon`, `discount`, `order`, `shop`, `for sale`, `free shipping`, `near me`(→ local 우선, 아래), `구매`, `가격`, `할인`
2. `local`: `near me`, `open now`, `near `(뒤 단어 존재), `근처`
3. `commercial`: `best`, `top`, `review`, `reviews`, `vs`, `versus`, `compare`, `comparison`, `alternative`, `alternatives`, `recommended`, `worth it`, `추천`, `비교`, `후기`
4. `navigational`: `login`, `log in`, `official`, `website`, `app`, `download`, `customer service`, `로그인`, `공식`, `앱`
5. `informational`: `is_question == true` 또는 `how`, `what`, `why`, `guide`, `ideas`, `tutorial`, `diy`, `tips`, `meaning`, `방법`, `팁`, `아이디어`
6. 그 외 `unknown`.
- `local`을 `transactional`보다 먼저 검사한다("near me"가 1번에 걸리지 않게).

**(c) 상대 점수 `score` (0~100)**

각 원시 히트에 대해:
- `position_factor = 1.0 / (1 + 0.15 * (rank - 1))` (rank 1 → 1.0, rank 2 → 0.87, rank 5 → 0.625 …)
- `platform_weight`: `google` 1.2 · `youtube` 1.0 · `pinterest` 0.9 · `amazon` 0.9
- `hit_score = platform_weight * (0.5 + 0.5 * position_factor)`
- Google 히트이고 `relevance`가 있으면: `hit_score *= (0.5 + 0.5 * min(1.0, relevance / 1000))`
- 키워드의 `raw = Σ hit_score` (모든 히트 합. 질의를 여러 개에서 나왔으면 히트가 여러 개)
- run 전체 `max_raw = max(raw of autocomplete rows)` (없으면 1.0)
- `score = clamp(round(100 * raw / max_raw), 0, 100)` — 최고 원점수 키워드가 100.
- PAA/related 행은 `score = 40` 고정(정규화에서 제외).

### 4.6 캐시 (`cache.py`)

- 키: `sha256("v1|ac|{platform}|{country}|{language}|{expansion.trim()}|{normalized_query}")[:32]` (질의 단위, depth 2 포함). depth 2 결과는 pool에 합쳐지므로 키가 달라도 무방.
- TTL **7일**(자동완성은 자주 바뀜). 실패/빈 결과는 10분.
- 백엔드: RapidAPI → SQLite(`cache.db`, WAL) 또는 Redis(`AC_CACHE_URL`) / Apify → Key-Value Store `cache-{hash}`(선택). 캐시 히트는 업스트림 호출 0·operation 카운터 미증가.
- 동일 질의가 여러 시드에서 나오면 run 내 메모리 dedupe로 1회만 호출.

### 4.7 오케스트레이션 (`pipeline.py`)

1. 검증 → 시드/플랫폼/국가/언어 정규화.
2. 질의 계획(4.2). `summary.counts.queries_planned` 기록.
3. 플랫폼별 `asyncio` 태스크로 질의 실행(호스트별 세마포어·토큰버킷), 결과 수집. 캐시 히트 우선.
4. `includeRelatedSearches`면 시드별 SERP 1회(병렬 2 제한) → PAA/related 히트 추가.
5. 병합(4.4) → 분류·점수(4.5) → 정렬 → 필터 → `maxResults` 컷.
6. SUMMARY·CSV 구성 → 반환.
7. 구조화 로그(JSON lines): `request_id`, 시드 수, 질의 수(계획/실행/캐시 히트/차단), 플랫폼별 히트 수, 소요 ms, warnings.

---

## 5. 율제한 · 방어

### 5.1 호스트별 레이트리밋 (프로세스 전역, 1~3초 완료 목표)
- 토큰버킷(용량=리필=초당 요청수): **Google** `suggestqueries.google.com` **15 rps**, **YouTube** `suggestqueries.google.com?ds=yt` **15 rps**(Google과 별도 버킷), **Pinterest** `pinterest.com` **10 rps**, **Amazon** `completion.amazon.*` **12 rps**, **Google SERP** `google.com` **1 rps**.
- 동시성 세마포어: Google 12, YouTube 12, Pinterest 10, Amazon 10, SERP 2.
- **레이턴시 예산(시드 1개·standard)**: Google 44÷15 ≈ 2.9s · YouTube 44÷15 ≈ 2.9s · Pinterest 27÷10 ≈ 2.7s · Amazon 27÷12 ≈ 2.3s → 4플랫폼 병렬로 **약 1~3초**(오버헤드 포함 최대 ~4s).
- **적응형 감속(AIMD)**: 어떤 호스트가 429를 내면 그 호스트의 rps를 절반으로 줄이고 30초마다 10%씩 회복(최하한 1 rps). 차단이 연속되면 5.2 서킷브레이커.
- 멀티워커 환경이면 RapidAPI 서버는 `--workers 1` 권장(프로세스 내 리미터로 충분). Redis 분산 리미터는 선택(`AC_DISTRIBUTED_RATE_LIMIT=1`).
- 대기 상한: 세마포어 대기 최대 30s → 초과 시 `UPSTREAM_TIMEOUT`.

### 5.2 재시도 · 서킷브레이커 · 타임아웃
- 재시도(tenacity): 429/5xx/소켓 타임아웃만 0.8s → 1.6s → 3.2s(+jitter 0~0.4s), 최대 3회. `Retry-After` 존중(최대 10s). **429를 받으면 5.1 AIMD로 그 호스트 rps를 절반으로 감속**한 뒤 재시도.
- 400/403/캡차: 재시도하지 않고 그 질의만 실패 처리.
- 서킷브레이커: 플랫폼별 최근 60초 5연속 차단(403/429/캡차) → 60초간 해당 플랫폼 빠른 실패(코드 `UPSTREAM_BLOCKED:{platform}`).
- 타임아웃: 자동완성 질의 10s, SERP 15s, 전체 180s(actor 300s).
- 입력 가드: 시드 ≤ 50, 질의/시드/플랫폼 ≤ `maxQueriesPerSeed`(200), `maxResults` ≤ 10,000, `maxSuggestionsPerQuery` ≤ 20, `customPrefixes` ≤ 20, 응답 본문 ≤ 2MB.
- SSRF 없음: 업스트림 URL은 전부 코드 내 고정 템플릿 + `quote()`된 사용자 텍스트만 query/term/prefix 파라미터로 들어감(사용자 입력이 호스트·경로를 바꾸지 못함).

### 5.3 RapidAPI 서버 강제 (스펙 1의 7.1과 동일 패턴)
- `X-RapidAPI-Proxy-Secret` 상수시간 비교(`hmac.compare_digest`, 다중 시크릿 쉼표 구분). 헤더 없으면 `ALLOW_DIRECT=true`일 때만 통과, 프로덕션 403.
- `X-RapidAPI-Subscription` → 플랜 매핑(미지 값은 `BASIC`). `X-RapidAPI-User` 해시 → `acct_key`.
- 플랜별:

| plan | 가격 | 월 키워드 쿼터 | rps | seeds 상한/요청 | max_results 상한 | related searches |
|---|---|---|---|---|---|---|
| BASIC (Free) | $0 | 500 | 1 | 3 | 100 | 불가 |
| PRO | $19/월 | 25,000 | 3 | 25 | 2,000 | 허용 |
| ULTRA | $79/월 | 150,000 | 10 | 100 | 10,000 | 허용 |
| MEGA / CUSTOM | env `PLAN_CONFIG_JSON` | 500,000 | 20 | 100 | 10,000 | 허용 |

- **쿼터는 "반환된 키워드 행 수" 기준**: 요청 전 `reserve = min(max_results, len(seeds) * 120)` 예약(잔여량 부족 시 429 `QUOTA_EXCEEDED` + `usage.keywords_remaining`) → 완료 후 실제 `len(rows + related_rows)`만큼 차감하고 차액 환불. 예외/업스트림 전면 실패 시 전액 환불.
- 카운터 키 `acq:{acct_key}:{YYYY-MM}` (UTC 월, TTL 40일, Redis INCR 또는 SQLite). rps 토큰버킷 `acr:{acct_key}`.
- 응답 헤더: `X-Request-Id`, `X-RateLimit-Remaining`, `X-Quota-Remaining`.
- **Apify**: `defaultRunOptions {memoryMbytes: 1024, timeoutSecs: 300}`, `maxConcurrency` 5. `ACTOR_MAX_TOTAL_CHARGE_USD` 한도 도달 시 남은 행은 `skipped_charge_limit`로 정상 종료.

---

## 6. FastAPI / RapidAPI 구현 명세

- 앱 구성·미들웨어 순서·시크릿 검증·예외 핸들러는 **스펙 1의 7.1과 동일 패턴**(모듈 복사 재사용 가능).
- `POST /v1/autocomplete` (`app/routes.py`):
  - 본문 모델 `AutocompleteRequest`: `seeds: list[str] (1..50)`, `platforms: list[str] = [4개]`, `country="US"`, `language="en"`, `expansion="standard"`, `expand_position="suffix"`, `question_platforms=["google","youtube"]`, `include_questions=True`, `include_modifiers=False`, `include_related_searches=False`, `max_suggestions_per_query=10`, `depth=1`, `depth_top_n=5`, `max_results=1000`, `only_questions=False`, `exclude_keywords=[]`, `format="json"|"csv"`.
  - 흐름: 인증 → 검증(422) → rps(429) → 쿼터 예약 → `pipeline.run` → 성공 200 + `usage` / 비과금 실패 시 환불 + 에러 코드.
  - 동기 `def` 엔드포인트(스레드풀)로 두거나, 내부가 asyncio면 `async def` + `await`(httpx AsyncClient 공유). 어느 쪽이든 블로킹 호출 금지.
  - `format=csv`: `Response(media_type="text/csv; charset=utf-8-sig")` + `Content-Disposition: attachment; filename="keywords.csv"`.
- `GET /v1/platforms`: 지원 플랫폼·국가/Amazon 마켓플레이스 표(정적).
- `GET /v1/usage`: `{plan, keywords_used, keywords_limit, keywords_remaining, reset_at}`.
- `GET /v1/health`: `{"status":"ok","version":"1.0.0","time":...}`.
- OpenAPI `/docs`에 3.2 예시 요청·응답 포함.
- 배포: Dockerfile `python:3.12-slim`(ffmpeg 불필요), `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. Render 무료 콜드 스타트(16~31s) 주의 → 상시 인스턴스 또는 10분 핑(스펙 1의 7.3과 동일).

---

## 7. Apify Actor 구현 명세

### 7.1 `.actor/actor.json`

```json
{
  "actorSpecification": 1,
  "name": "keyword-autocomplete-all-in-one",
  "title": "All-in-One Keyword Autocomplete Scraper (MCP-Ready)",
  "description": "MCP-Ready keyword suggestions from Google, YouTube, Pinterest & Amazon search boxes — pure HTTP async (1–3 seconds), A–Z prefix/suffix + question keywords (how, what, why, best, vs) and People Also Ask. No login, no Google Ads token.",
  "version": "0.2",
  "buildTag": "latest",
  "meta": { "templateId": "python-start" },
  "defaultMemoryMbytes": 1024,
  "minMemoryMbytes": 512,
  "maxMemoryMbytes": 2048,
  "usesStandbyMode": false,
  "dockerfile": "../Dockerfile",
  "readme": "./README.md",
  "input": "./input_schema.json",
  "storages": { "dataset": "./dataset_schema.json" }
}
```

- Console/API `PUT /v2/actors/{actorId}` 로 설정: `categories: ["SEO_TOOLS", "MARKETING", "AI"]`, `seoTitle: "Keyword Autocomplete: Google · YouTube · Pinterest · Amazon"`(59자), `seoDescription`: 10.1 값(148자).
- title(51자)·description(233자) 모두 규격 이내. **title·description 첫머리에 `MCP-Ready` 배치.**

### 7.2 `.actor/pay_per_event.json`

```json
{
  "keyword-row": {
    "eventTitle": "Autocomplete keyword row",
    "eventDescription": "Charged once per unique keyword row returned from Google, YouTube, Pinterest or Amazon autocomplete (deduplicated across platforms).",
    "eventPriceUsd": 0.00035
  },
  "related-search-row": {
    "eventTitle": "People Also Ask / related search row",
    "eventDescription": "Charged once per People Also Ask or Related searches row returned when Include related searches (Google SERP) is enabled.",
    "eventPriceUsd": 0.0005
  }
}
```

- Primary = `keyword-row`. **시작비 $0**: 합성 `apify-actor-start`는 가격 0 또는 미사용, `apify-default-dataset-item` 제거(또는 $0).
- 가격 밴드 **$0.35~$0.50 / 1K 행**: 키워드 행 **$0.00035/행 = $0.35/1K** · PAA·연관검색 행 **$0.0005/행 = $0.50/1K**.
- 과금 예: 1,000 키워드 = **$0.35** · 1 시드×4플랫폼×standard(A~Z+질문, ~250키워드) ≈ **$0.09** · PAA/연관 10행 = $0.005.
- `related-search-row`는 `includeRelatedSearches=true`이고 실제 행이 있을 때만.

### 7.3 `actor_main.py` 골격

```python
import asyncio
from apify import Actor
from ac_core.pipeline import Pipeline
from ac_core.models import ActorInput

async def main() -> None:
    async with Actor:
        raw = await Actor.get_input() or {}
        inp = ActorInput.from_raw(raw)
        proxy = await Actor.create_proxy_configuration(actor_proxy_input=raw.get("proxyConfiguration"))
        result = await Pipeline(proxy=proxy).run(inp)     # rows, summary, csv
        rows = result.rows
        auto_rows = [r for r in rows if r["type"] == "autocomplete"]
        rel_rows = [r for r in rows if r["type"] != "autocomplete"]

        charged_auto = 0
        if auto_rows:
            c = await Actor.charge("keyword-row", count=len(auto_rows),
                                   idempotency_key=f"kw:{inp.fingerprint()}")
            charged_auto = min(c.charged_count, len(auto_rows))
        charged_rel = 0
        if rel_rows and charged_auto == len(auto_rows):
            c2 = await Actor.charge("related-search-row", count=len(rel_rows),
                                    idempotency_key=f"rel:{inp.fingerprint()}")
            charged_rel = min(c2.charged_count, len(rel_rows))

        to_push = auto_rows[:charged_auto] + rel_rows[:charged_rel]
        await Actor.push_data(to_push)                    # 과금된 행만 push

        skipped = len(rows) - len(to_push)
        if skipped:
            await Actor.push_data({"success": False, "status": "skipped_charge_limit",
                                   "error": {"code": "CHARGE_LIMIT_REACHED",
                                             "message": f"Charge limit reached. {skipped} rows were not charged or returned."}})
        summary = {**result.summary, "rows": len(to_push), "charged": charged_auto + charged_rel,
                   "skipped_charge_limit": skipped}
        await Actor.set_value("SUMMARY", summary)
        if inp.csv:
            await Actor.set_value("RESULTS.csv", result.csv, content_type="text/csv; charset=utf-8")

if __name__ == "__main__":
    asyncio.run(main())
```

- `idempotency_key`는 입력(시드·플랫폼·국가·언어·expansion 등) 해시로 중복 과금 방지.
- Actor 환경변수: 없음(외부 키 불필요) — `CACHE_BACKEND=kvstore`, `LOG_LEVEL`, `HTTPS_PROXY`(Apify 프록시 사용 시 SDK가 제공).

### 7.4 배포·퍼블리시 체크리스트

1. `apify push` → Console Monetization(7.2) → categories·seoTitle·seoDescription → 아이콘 512×512 → 샘플 실행 1회(`seeds:["ceramic mug"]`, 4플랫폼, standard).
2. README(10.2) 붙여넣기. **H1에 79자 전체 표기명**, 첫 문단에 `MCP-Ready`, `keyword autocomplete`, `Google`, `YouTube`, `Pinterest`, `Amazon`, `no login`, `1–3 seconds` 포함.
3. `docs/mcp.md`(툴 스키마) 포함 확인 — MCP-Ready.
4. `ACTOR_TEST_PAY_PER_EVENT=true python -m actor_main` 로컬 검증 → `charging-log` 확인(keyword-row $0.00035 count = 자동완성 행 수, related-search-row $0.0005 = PAA/연관 행 수, 시작비 $0).
5. 실데이터 스모크: `RUN_LIVE_TESTS=1 python scripts/smoke_live.py` → 4개 플랫폼 모두 1건 이상 키워드 반환 + 시드 1개 standard 4플랫폼 **1~3초** 기록 확인.
6. Store 검색에서 `keyword autocomplete`, `autocomplete scraper`, `keyword suggestions`, `google autocomplete`, `amazon autocomplete`, `youtube keyword`, `mcp keyword` 노출 확인.
7. **월 5개 신규 공개 한도**(2026-12-14~) — 글로벌 툴 3종 중 1개로 슬롯 사용.

---

## 8. 환경변수 (`.env.example`)

```dotenv
# --- core ---
LOG_LEVEL=INFO
CACHE_BACKEND=sqlite            # sqlite | redis | kvstore
CACHE_PATH=./data/cache.db
REDIS_URL=
AC_CACHE_TTL_DAYS=7
AC_NEGATIVE_TTL_MINUTES=10

# --- rate limits (per host, rps — 1~3s target for 1 seed, standard) ---
RL_GOOGLE_SUGGEST_RPS=15       # Google Suggest
RL_YOUTUBE_RPS=15              # YouTube Suggest (separate bucket)
RL_PINTEREST_RPS=10
RL_AMAZON_RPS=12
RL_GOOGLE_SERP_RPS=1
AC_AIMD_ENABLED=1              # 429 → halve host rps, recover 10% per 30s
AC_DISTRIBUTED_RATE_LIMIT=0

# --- HTTP ---
HTTP_TIMEOUT_SEC=10.0
SERP_TIMEOUT_SEC=15
USER_AGENTS=                    # 비우면 내장 Chrome UA 목록 사용

# --- RapidAPI surface ---
RAPIDAPI_PROXY_SECRET=
ALLOW_DIRECT=false
PLAN_CONFIG_JSON=               # 선택: MEGA/CUSTOM 오버라이드
QUOTA_BACKEND=sqlite            # sqlite | redis

# --- Tests ---
RUN_LIVE_TESTS=0
```

---

## 9. 테스트 계획 · 수용 기준

| 파일 | 검증 |
|---|---|
| `tests/test_expansions.py` | `seed_only`=1질의, `standard`= **Google/YouTube 44질의(seed+17질문+26알파벳) · Pinterest/Amazon 27질의**, `full`=66/49질의, `questionPlatforms` 기본 ["google","youtube"], 접두/접미/둘 다, `expandAlphabetDigits` 0~9, 언어별 질문 표(en 17개 — best·vs 포함 · ko/es/de), `customPrefixes`, `maxQueriesPerSeed` 컷 순서 + `QUERY_CAP_REACHED`, 질의 중복 제거. |
| `tests/test_parsers.py` | 4개 플랫폼 실측 형식 fixture(아래) → `Suggestion` 목록 정확(text, rank, relevance): Google chrome JSON(15개·relevance 배열·suggesttype), Google JSONP 폴백, YouTube firefox JSON, Pinterest items(query/user 혼합 → query만), Amazon suggestions[].value, 오류 응답(400/429/빈 본문) → 예외/빈 결과. |
| `tests/test_merge_scoring.py` | 정규화 dedupe(대소문자·공백·NFC), 교차 플랫폼 병합(`platforms` 순서, best_rank, relevance 최댓값, hits, best_query), 첫 등장 expansion, `matched_queries` 최대 10, exclude/onlyQuestions 필터, `score` 공식(최고 raw=100, position_factor·platform_weight·relevance 인자), PAA 행 score=40, PAA+자동완성 중복 시 자동완성 우선. |
| `tests/test_intent.py` | EN/KO/ES 골든 20케이스: question_type(how_to/what_is/why/when/where/who/which/yes_no/other_question/null), intent 우선순위(local > transactional, commercial, navigational, informational, unknown). |
| `tests/test_serp.py` | PAA `data-q` 추출 fixture HTML + Related searches 링크 fixture → 행 매핑; 동의 페이지/캡차 HTML → `SERP_BLOCKED` warning; 빈 결과 → `SERP_PARSE_EMPTY`. |
| `tests/test_ratelimit.py` | fake clock으로 호스트별 rps(15/15/10/12/1) 간격 보장, **AIMD**(429 → 해당 호스트 rps 절반·30초당 10% 회복·최하한 1), 429/5xx 재시도 횟수, 400/403 무재시도, 서킷브레이커 5연속 차단 → 60초 빠른 실패. |
| `tests/test_mcp_schema.py` | `docs/mcp.md`의 툴 스키마(입력 `seeds`/`platforms`/`expansion`/`questionPlatforms`…, 출력 row 키)가 Pydantic 모델·3.2 스키마와 일치하는지 검증. |
| `tests/test_cache.py` | 키 결정성, 7일 TTL, 실패 10분, 같은 질의 2회 호출 시 1회만 업스트림. |
| `tests/test_pipeline.py` | mock 프로바이더 4종으로: 부분 실패 warning, 전면 실패 → `UPSTREAM_BLOCKED`, `maxResults` 컷 + warning, `onlyQuestions`, CSV 컬럼, SUMMARY counts. |
| `tests/test_api.py` | 시크릿 불일치 403, 헤더 누락 `ALLOW_DIRECT=false` 403, 플랜별 쿼터(500/25,000/150,000)·예약→정산→차액 환불·초과 429, rps 429, seeds 51개 422, 잘못된 platform 422, `format=csv` 헤더/본문, 에러 엔벨로프. |
| `tests/test_actor.py` | `ACTOR_TEST_PAY_PER_EVENT=true`: 자동완성 10행 + PAA 2행 → `keyword-row` count 10 + `related-search-row` count 2, charge limit 시 `skipped_charge_limit` 행 push·과금 0, 실패 0행이면 이벤트 없음. |
| `tests/test_live.py` (`RUN_LIVE_TESTS=1`) | 실제 호출: Google/YouTube/Pinterest/Amazon(US) 각 1질의 이상 결과, `onlyQuestions` 샘플, Google SERP PAA(성공·차단 모두 허용). 시드 1개·standard·4플랫폼 소요시간 기록 — **1~3초 목표**(5초 초과 시 경고, 15초 상한 실패). |

**수용 기준**
- `pytest -q`가 네트워크 없이 전부 통과(fixture만 사용).
- 3.2 스키마·3.4 에러 표와 실제 응답 일치. `warnings`에 부분 실패가 담김.
- 4개 플랫폼 모두 로그인·API키 없이 동작(라이브 스모크 확인). **브라우저 의존성 0**(httpx+asyncio만 사용, Playwright/Selenium 미포함).
- 시드 1개·standard·4플랫폼 **약 1~3초** 완료(레이트리밋·AIMD 포함).
- Apify 이벤트 2종(**$0.00035/$0.0005**)·primary·**시작비 $0**·과금 = push 행 수.
- title 51자·seoTitle 59자·description 233자·seoDescription 148자 확인.
- `docs/mcp.md` 툴 스키마가 입출력 모델과 일치(MCP-Ready).
- README·리스팅 카피가 10·11절과 문자 단위 일치.

---

## 10. Apify Store 리스팅 (영문, 그대로 붙여넣기)

### 10.1 제목·검색 메타 (글자수 검증 완료)

- **Actor name (slug)**: `keyword-autocomplete-all-in-one`
- **title (51자)**: `All-in-One Keyword Autocomplete Scraper (MCP-Ready)`
- **seoTitle (59자)**: `Keyword Autocomplete: Google · YouTube · Pinterest · Amazon`
- **description (233자, ≤300자)**:
  `MCP-Ready keyword suggestions from Google, YouTube, Pinterest & Amazon search boxes — pure HTTP async (1–3 seconds), A–Z prefix/suffix + question keywords (how, what, why, best, vs) and People Also Ask. No login, no Google Ads token.`
- **seoDescription (148자, 140–156자)**:
  `MCP-Ready keyword autocomplete from Google, YouTube, Pinterest & Amazon: fast HTTP, A–Z + question keywords like how, what, why, best, vs. No login.`
- **categories**: `["SEO_TOOLS", "MARKETING", "AI"]`
- **타겟 키워드 배치**: title에 `All-in-One`, `Keyword Autocomplete Scraper`, **`MCP-Ready`**; seoTitle에 `Keyword Autocomplete`, `Google`, `YouTube`, `Pinterest`, `Amazon`; README H1에 전체 표기명, H2/FAQ에 `keyword autocomplete`, `autocomplete scraper`, `keyword suggestions`, `google autocomplete`, `youtube keyword suggestions`, `pinterest keyword suggestions`, `amazon autocomplete`, `question keywords`, `people also ask`, `related searches`, `no login`, `MCP-Ready`, `pure HTTP`, `1–3 seconds`. (제미나이 리서치 반영: MCP-Ready·순수 HTTP 1~3초·A–Z 접두/접미 + 질문 how/what/why/best/vs)

### 10.2 `.actor/README.md` (전문)

```markdown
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
```

### 10.3 게시 후 SEO 점검
- Store 검색: `keyword autocomplete`, `autocomplete scraper`, `keyword suggestions`, `google autocomplete`, `youtube keyword`, `amazon autocomplete`, `pinterest keyword`, `mcp keyword` 각각 상위 100 내 노출 확인.
- 입력 라벨에도 키워드 포함: "Seed keywords (Google · YouTube · Pinterest · Amazon autocomplete)", "Platforms", "Platforms for question keywords".

---

## 11. RapidAPI 리스팅 (영문, `docs/rapidapi_listing.md`로 저장)

- **API name (35자)**: `All-in-One Keyword Autocomplete API`
- **API slug/host 예**: `keyword-autocomplete-api` (RapidAPI가 `keyword-autocomplete-api.p.rapidapi.com`)
- **Short description (79자)**: `Google, YouTube, Pinterest & Amazon autocomplete keywords with questions & PAA.`
- **Category**: `SEO` (없으면 `Keywords`/`Marketing`)
- **Tags**: `keyword autocomplete, keyword suggestions, keyword research, google autocomplete, youtube keywords, pinterest keywords, amazon autocomplete, people also ask, long tail keywords, seo, content marketing`

**Long description (그대로)**:

```markdown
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
```

**엔드포인트별 문서 요약 (RapidAPI endpoint description)**

| Endpoint | Summary | Description |
|---|---|---|
| `POST /v1/autocomplete` | Bulk autocomplete keywords from 4 platforms | Body: `seeds` (1–50), `platforms` (google/youtube/pinterest/amazon), `country`, `language`, `expansion` (seed_only/questions/alphabet/standard/full), `include_related_searches` (bool), `max_results`, `only_questions`, `format` (json/csv). Returns rows + summary + usage. |
| `GET /v1/platforms` | Supported platforms & marketplaces | Static list of platforms, country/language hints and Amazon marketplace codes. |
| `GET /v1/usage` | Monthly usage | Returns plan, keywords used/limit/remaining, reset time. |
| `GET /v1/health` | Health check | No auth. |

**요금제(대시보드 설정)** — Basic: **$0**, 500키워드/월, 1 rps · Pro: **$19/월**, 25,000키워드/월, 3 rps · Ultra: **$79/월**, 150,000키워드/월, 10 rps.

---

## 12. 리스크 · 컴플라이언스 메모

- **공개 엔드포인트 이용**: 로그인·쿠키·우회 없이 누구나 받는 공개 자동완성 응답만 사용한다. 캡차/로그인월 우회 코드는 넣지 않는다.
- **약관**: Google/YouTube/Pinterest/Amazon 각각의 약관·robots·이용 제한을 존중한다. 빠른 1~3초 응답을 위해 호스트별 rps 상한(Google 15 · YouTube 15 · Pinterest 10 · Amazon 12)을 두되, **429 시 AIMD로 자동 감속**(절반→30초당 10% 회복)한다. 결과는 "suggestions"이며 검색량이 아님을 README·RapidAPI 설명에 명시(별도 검색량 API는 스펙 3).
- **의존성**: 자동완성 엔드포인트는 예고 없이 형식이 바뀔 수 있다 → 프로바이더별 파서 격리 + `PROVIDER_PARSE_ERROR` + 라이브 스모크(`RUN_LIVE_TESTS=1`)로 조기 감지.
- **원가**: 외부 API 비용 0. 컴퓨트·프록시(옵션 SERP)만. PPE **$0.00035/키워드 = $0.35/1K** (밴드 $0.35~$0.50/1K, 시작비 $0) → 마진 충분(Apify 20% 수수료 후에도).
- **Apify 월 5개 신규 공개 한도**: 이 액터는 3종 중 하나로 슬롯 사용.
- **프록시**: Google SERP(옵션)만 프록시가 필요할 수 있음 — 기본 자동완성은 프록시 없이 동작(실측).

---

## 13. 인수인계 체크리스트 (클로드 결과 검수용)

- [ ] `pytest -q`가 네트워크 없이 통과(4개 플랫폼 fixture 포함)
- [ ] 4개 플랫폼 질의·파싱·부분 실패 warning 동작
- [ ] 확장 계획(standard: Google/YouTube 44질의 · Pinterest/Amazon 27질의, full 66/49, 질문 언어 표 en 17개(best·vs 포함), questionPlatforms, maxQueriesPerSeed 컷)
- [ ] 순수 HTTP + asyncio 비동기(브라우저 의존성 0) · 시드 1개 standard 4플랫폼 **1~3초** 레이턴시(레이트리밋 15/15/10/12 + AIMD)
- [ ] 병합·질문 유형·의도·score 공식 구현
- [ ] (옵션) Google SERP PAA/related 파싱 + 실패 시 `SERP_BLOCKED` warning
- [ ] **MCP-Ready**: `docs/mcp.md` 툴 스키마가 입력·출력 모델과 일치
- [ ] Apify 이벤트 2종($0.00035 / $0.0005)·primary·**시작비 $0**·과금=push 행 수·charge limit 처리
- [ ] RapidAPI 시크릿/플랜 쿼터(키워드 수 기준)/예약·정산·환불/rps 테스트 통과
- [ ] actor.json title 51자·seoTitle 59자·description 233자·seoDescription 148자·README H1 79자 전체 표기명 일치 · title/description에 **MCP-Ready** 표기
- [ ] README/리스팅 카피가 10·11절과 문자 단위 일치
- [ ] `.env.example` 누락 변수 없음
