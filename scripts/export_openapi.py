"""Write openapi.json for RapidAPI import.  PUBLIC_BASE_URL=https://host python scripts/export_openapi.py"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
os.environ.setdefault("CACHE_BACKEND", "none")
os.environ.setdefault("QUOTA_BACKEND", "memory")

from app.main import create_app  # noqa: E402

spec = create_app().openapi()
spec["servers"] = [{"url": os.environ.get("PUBLIC_BASE_URL", "https://YOUR-DEPLOYED-HOST")}]
(ROOT / "openapi.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("wrote openapi.json:", ", ".join(spec["paths"]))
