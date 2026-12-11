"""A thin compatibility layer to use Javascript regular expressions in Python."""

__version__ = "1.0.1"
__all__ = ["NotJavascriptRegex", "compile", "parse"]

from ._impl import NotJavascriptRegex, compile, parse
