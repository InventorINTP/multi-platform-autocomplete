import pytest

from ac_core.intent import intent, question_type


@pytest.mark.parametrize("kw,lang,qt", [
    ("how to make ceramic mug", "en", "how_to"),
    ("how ceramic mugs are made", "en", "how_to"),
    ("what is a ceramic mug", "en", "what_is"),
    ("what's the best mug", "en", "what_is"),
    ("which mug is best", "en", "what_is"),  # spec 4.5a rule 2 maps English "which" to what_is
    ("why ceramic mugs crack", "en", "why"),
    ("when to replace mugs", "en", "when"),
    ("where to buy mugs", "en", "where"),
    ("who invented the mug", "en", "who"),
    ("can ceramic mugs go in microwave", "en", "yes_no"),
    ("are ceramic mugs safe", "en", "yes_no"),
    ("ceramic mug?", "en", "other_question"),
    ("ceramic mug set", "en", None),
    ("머그컵 만드는 방법", "ko", "how_to"),
    ("머그컵 왜 깨질까", "ko", "why"),
    ("어떤 머그컵", "ko", "which"),
    ("cómo hacer una taza", "es", "how_to"),
    ("cuál es la mejor taza", "es", "which"),
    ("es seguro el microondas", "es", "yes_no"),
    ("wie macht man tassen", "de", "how_to"),
    ("なぜマグカップ", "ja", "why"),
])
def test_question_type(kw, lang, qt):
    assert question_type(kw, lang) == qt


def test_foreign_prefix_needs_matching_language():
    assert question_type("come on mug", "en") is None
    assert question_type("come fare una tazza", "it") == "how_to"


@pytest.mark.parametrize("kw,isq,expected", [
    ("ceramic mug near me", False, "local"),            # local beats transactional
    ("pottery studio near downtown", False, "local"),
    ("buy ceramic mug", False, "transactional"),
    ("ceramic mug price", False, "transactional"),
    ("머그컵 할인", False, "transactional"),
    ("best ceramic mug", False, "commercial"),
    ("ceramic vs glass mug", False, "commercial"),
    ("머그컵 추천", False, "commercial"),
    ("starbucks app", False, "navigational"),
    ("ceramic mug ideas", False, "informational"),
    ("ceramic mugs safe", True, "informational"),
    ("ceramic mug set", False, "unknown"),
    ("apple mug", False, "unknown"),                    # "app" is a whole word only
])
def test_intent(kw, isq, expected):
    assert intent(kw, isq) == expected
