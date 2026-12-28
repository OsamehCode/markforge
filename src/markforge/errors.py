"""Exceptions raised by markforge."""

from __future__ import annotations


class MarkforgeError(Exception):
    """Base class for all markforge errors."""


class UnsupportedFormatError(MarkforgeError, ValueError):
    """Raised when a file suffix / format name is not supported."""

    def __init__(self, format_name: str, supported: tuple[str, ...] = ()) -> None:
        """Store the offending format and build a helpful message."""
        self.format_name = format_name
        self.supported = supported
        shown = format_name or "(no extension)"
        message = f"unsupported format: {shown!r}"
        if supported:
            message += "; supported formats: " + ", ".join(supported)
        super().__init__(message)


class ConversionError(MarkforgeError, ValueError):
    """Raised when input is corrupt or cannot be parsed as its format."""
