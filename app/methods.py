"""Backward-compatible entrypoint — handlers live in app.api. """

from app.api import call_bot_api, supported_methods

__all__ = ["call_bot_api", "supported_methods"]
