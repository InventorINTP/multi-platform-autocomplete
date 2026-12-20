from .amazon import MARKETPLACES, AmazonProvider
from .base import Provider, ProviderBlocked, ProviderParseError, RequestSpec, Suggestion
from .google import GoogleProvider
from .pinterest import PinterestProvider
from .youtube import YouTubeProvider


def default_providers() -> dict[str, Provider]:
    return {"google": GoogleProvider(), "youtube": YouTubeProvider(),
            "pinterest": PinterestProvider(), "amazon": AmazonProvider()}


__all__ = ["MARKETPLACES", "AmazonProvider", "GoogleProvider", "PinterestProvider", "Provider", "ProviderBlocked",
           "ProviderParseError", "RequestSpec", "Suggestion", "YouTubeProvider", "default_providers"]
