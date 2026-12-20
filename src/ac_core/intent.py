"""Rule-based question type and search intent (spec 4.5 a/b). Heuristics, not a model."""
from __future__ import annotations

import re

# English rules apply to every request (spec order). Note: English "which" maps to what_is, as the spec's
# rule 2 says; `which` is reached through the other languages' tables (cuál, welche, quel, ...).
_EN: list[tuple[str, re.Pattern]] = [
    ("how_to", re.compile(r"^(how to|how)\b")),
    ("what_is", re.compile(r"^(what's|what|which)\b")),
    ("why", re.compile(r"^why\b")),
    ("when", re.compile(r"^when\b")),
    ("where", re.compile(r"^where\b")),
    ("who", re.compile(r"^who\b")),
]
_YES_NO = re.compile(r"^(is|are|can|could|do|does|did|will|would|should|have|has|am)\b")

# Korean words are matched anywhere in the keyword (Korean question words are not always first).
_KO: list[tuple[str, tuple[str, ...]]] = [
    ("how_to", ("어떻게", "방법")), ("what_is", ("무엇", "뭐")), ("why", ("왜",)), ("when", ("언제",)),
    ("where", ("어디",)), ("who", ("누구",)), ("which", ("어떤",)),
]

# Prefix words of the other languages in the question table (spec 4.2), applied only for that request language
# so that e.g. Spanish "es" or Italian "come" do not misfire on English keywords.
_LANG_PREFIX: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "es": [("how_to", ("cómo", "como")), ("what_is", ("qué", "que")), ("why", ("por qué",)), ("when", ("cuándo",)),
           ("where", ("dónde",)), ("who", ("quién",)), ("which", ("cuál",)), ("yes_no", ("es", "son", "puedo"))],
    "de": [("how_to", ("wie",)), ("what_is", ("was",)), ("why", ("warum",)), ("when", ("wann",)), ("where", ("wo",)),
           ("who", ("wer",)), ("which", ("welche",)), ("yes_no", ("ist", "sind", "kann"))],
    "fr": [("how_to", ("comment",)), ("what_is", ("quoi",)), ("why", ("pourquoi",)), ("when", ("quand",)),
           ("where", ("où",)), ("who", ("qui",)), ("which", ("quel",)), ("yes_no", ("est", "sont", "peut"))],
    "pt": [("how_to", ("como",)), ("what_is", ("o que",)), ("why", ("por que",)), ("when", ("quando",)),
           ("where", ("onde",)), ("who", ("quem",)), ("which", ("qual",)), ("yes_no", ("é", "são"))],
    "it": [("how_to", ("come",)), ("what_is", ("cosa",)), ("why", ("perché",)), ("when", ("quando",)),
           ("where", ("dove",)), ("who", ("chi",)), ("which", ("quale",)), ("yes_no", ("è",))],
    "ja": [("how_to", ("どうやって",)), ("why", ("なぜ",)), ("what_is", ("何",)), ("when", ("いつ",)),
           ("where", ("どこ",)), ("who", ("誰",)), ("which", ("どれ",))],
    "nl": [("how_to", ("hoe",)), ("what_is", ("wat",)), ("why", ("waarom",)), ("when", ("wanneer",)),
           ("where", ("waar",)), ("who", ("wie",)), ("which", ("welke",))],
    "id": [("how_to", ("bagaimana",)), ("what_is", ("apa",)), ("why", ("mengapa",)), ("when", ("kapan",)),
           ("where", ("di mana",)), ("who", ("siapa",))],
}
_NO_SPACE_LANGS = {"ja"}  # Japanese words are matched anywhere


def question_type(keyword: str, language: str = "en") -> str | None:
    k = keyword.strip().lower()
    if not k:
        return None
    for name, pat in _EN:
        if pat.search(k):
            return name
    for name, words in _KO:
        if any(w in k for w in words):
            return name
    lang = language.split("-")[0].lower()
    for name, words in _LANG_PREFIX.get(lang, []):
        for w in words:
            if (w in k) if lang in _NO_SPACE_LANGS else re.match(rf"{re.escape(w)}(\s|$)", k):
                return name
    if _YES_NO.search(k):
        return "yes_no"
    if k.endswith("?"):
        return "other_question"
    return None


def _words(*ws: str) -> re.Pattern:
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in ws) + r")\b")


_LOCAL = [_words("near me", "open now"), re.compile(r"\bnear \S"), re.compile("근처")]
_TRANSACTIONAL = [_words("buy", "price", "cheap", "sale", "coupon", "discount", "order", "shop", "for sale",
                         "free shipping"), re.compile("구매|가격|할인")]
_COMMERCIAL = [_words("best", "top", "review", "reviews", "vs", "versus", "compare", "comparison", "alternative",
                      "alternatives", "recommended", "worth it"), re.compile("추천|비교|후기")]
_NAVIGATIONAL = [_words("login", "log in", "official", "website", "app", "download", "customer service"),
                 re.compile("로그인|공식|앱")]
_INFORMATIONAL = [_words("how", "what", "why", "guide", "ideas", "tutorial", "diy", "tips", "meaning"),
                  re.compile("방법|팁|아이디어")]


def intent(keyword: str, is_question: bool) -> str:
    k = keyword.lower()
    for name, pats in (("local", _LOCAL), ("transactional", _TRANSACTIONAL), ("commercial", _COMMERCIAL),
                       ("navigational", _NAVIGATIONAL)):
        if any(p.search(k) for p in pats):
            return name
    if is_question or any(p.search(k) for p in _INFORMATIONAL):
        return "informational"
    return "unknown"
