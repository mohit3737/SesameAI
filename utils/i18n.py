"""
Compatibility wrapper re-exporting from central `translations` package.
"""
from translations import LANG_OPTIONS, get_language, set_language, t

__all__ = ["LANG_OPTIONS", "get_language", "set_language", "t"]
