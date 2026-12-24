"""Typing helpers that the oldest supported Python lacks."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing_extensions import override
else:

    def override(f):
        """`typing.override` (3.12+), for the type checker only."""
        return f


__all__ = ["override"]
