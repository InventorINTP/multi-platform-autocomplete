"""docs/mcp.md (MCP-Ready), Apify input schema and listing copy stay in step with the code and the spec."""
import json
import re
import subprocess
import sys
from pathlib import Path

from ac_core.models import ActorInput, KeywordRow

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs" / "spec_4_multi_platform_autocomplete.md"


def mcp_json() -> dict:
    text = (ROOT / "docs" / "mcp.md").read_text(encoding="utf-8")
    return json.loads(re.search(r"```json\n(.*)\n```", text, re.S).group(1))


def test_mcp_doc_is_fresh():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "export_mcp.py"), "--check"])
    assert r.returncode == 0, "run python scripts/export_mcp.py"


def test_mcp_input_matches_actor_input_and_input_schema():
    t = mcp_json()
    props = set(t["inputSchema"]["properties"])
    assert {"seeds", "platforms", "expansion", "questionPlatforms", "expandPosition", "includeRelatedSearches"} <= props
    apify = json.loads((ROOT / ".actor" / "input_schema.json").read_text())
    assert props == set(apify["properties"]) - {"proxyConfiguration"}
    assert set(ActorInput.model_fields) - {"proxyConfiguration"} == props
    assert t["inputSchema"]["required"] == ["seeds"] == apify["required"]


def test_mcp_output_row_keys_match_spec_3_2():
    t = mcp_json()
    row_keys = set(t["outputSchema"]["properties"]["rows"]["items"]["properties"])
    spec_keys = {"success", "keyword", "normalized_keyword", "type", "platforms", "found_in_count", "per_platform",
                 "seed", "expansion", "matched_queries", "is_question", "question_type", "intent", "score",
                 "word_count", "char_count", "country", "language"}
    assert row_keys == spec_keys == set(KeywordRow.model_fields)


def test_input_schema_defaults_match_model():
    apify = json.loads((ROOT / ".actor" / "input_schema.json").read_text())
    for name, prop in apify["properties"].items():
        if "default" in prop and name != "proxyConfiguration":
            f = ActorInput.model_fields[name]
            default = f.default_factory() if f.default_factory else f.default
            assert default == prop["default"], name


def test_actor_json_lengths():
    a = json.loads((ROOT / ".actor" / "actor.json").read_text())
    assert len(a["title"]) == 51 and a["title"].endswith("(MCP-Ready)")
    assert len(a["description"]) == 213 and a["description"].startswith("MCP-Ready")
    assert "People Also Ask" not in a["description"]
    readme = (ROOT / ".actor" / "README.md").read_text(encoding="utf-8")
    h1 = readme.splitlines()[0][2:]
    assert h1 == "All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)" and len(h1) == 79


def _spec_block(start_heading: str, end_marker: str) -> str:
    """Body of the outer ```markdown block after `start_heading`: it closes at the last bare ``` before `end_marker`."""
    lines = SPEC.read_text(encoding="utf-8").split("\n")
    i = next(n for n, l in enumerate(lines) if l.startswith(start_heading))
    j = next(n for n in range(i, len(lines)) if lines[n] == "```markdown")
    stop = next(n for n in range(j, len(lines)) if lines[n].startswith(end_marker))
    k = max(n for n in range(j + 1, stop) if lines[n] == "```")
    return "\n".join(lines[j + 1:k]) + "\n"


def test_store_readme_does_not_advertise_paa():
    # The optional Google SERP step returns no rows from a plain-HTTP client (SERP_BLOCKED),
    # so the Store README (adapted from spec 10.2) must not advertise it.
    readme = (ROOT / ".actor" / "README.md").read_text(encoding="utf-8")
    assert "People Also Ask" not in readme
    assert "Related searches" not in readme
    assert "related-search-row" not in readme


def test_rapidapi_listing_does_not_advertise_paa():
    # The RapidAPI listing (adapted from spec 11) must not advertise the unavailable feature.
    listing = (ROOT / "docs" / "rapidapi_listing.md").read_text(encoding="utf-8")
    assert "People Also Ask" not in listing
    assert "PAA" not in listing
    assert "Related searches" not in listing


def test_env_example_lists_every_setting():
    from ac_core.config import Settings

    env = (ROOT / ".env.example").read_text()
    keys = {l.split("=")[0] for l in env.splitlines() if "=" in l and not l.startswith("#")}
    wanted = {k.upper() for k in Settings.model_fields} - {"VERSION"}
    assert wanted <= keys, wanted - keys
