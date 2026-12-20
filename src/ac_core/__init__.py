"""All-in-One Keyword Autocomplete Scraper (Google · YouTube · Pinterest · Amazon)."""
from .config import Settings
from .errors import AppError, ErrorCode
from .models import ActorInput, AutocompleteOptions, KeywordRow, RunResult
from .normalize import build_options
from .pipeline import Pipeline

__version__ = "1.0.0"
__all__ = ["ActorInput", "AppError", "AutocompleteOptions", "ErrorCode", "KeywordRow", "Pipeline", "RunResult",
           "Settings", "build_options"]
