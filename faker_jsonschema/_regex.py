r"""
Generate random strings from a parsed (JS-translated) regular expression.

The parse tree comes from :func:`js_regex.parse`, which has already replaced
``\d``, ``\w``, ``\s`` and ``$`` with their ECMA-262 meanings, so the
strings produced here follow JS semantics.  All randomness comes from the
``random.Random`` passed in (Faker's), so output follows ``Faker.seed``.

Lookarounds and word boundaries are not generated for: the caller checks each
candidate against the compiled pattern and retries.
"""

import random
import string
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    # typeshed describes these modules under their pre-3.11 names only
    import sre_constants
    import sre_parse
else:
    import re._constants as sre_constants
    import re._parser as sre_parse

#: Characters to draw from for ``.`` and negated classes.
_POOL: str = string.ascii_letters + string.digits + string.punctuation + " "

_REPEATS = (sre_constants.MAX_REPEAT, sre_constants.MIN_REPEAT)
_POSSESSIVE_REPEAT = getattr(sre_constants, "POSSESSIVE_REPEAT", None)
_ATOMIC_GROUP = getattr(sre_constants, "ATOMIC_GROUP", None)


class RegexStringGenerator:
    """
    Build one random string that a parsed pattern can match.

    *repeat_extra* bounds how far an open-ended repeat (``*``, ``+``,
    ``{n,}``) goes past its minimum.
    """

    def __init__(self, rnd: random.Random, repeat_extra: int = 10):
        self.rnd = rnd
        self.repeat_extra = repeat_extra
        self.groups: dict[int, str] = {}

    def generate(self, parsed: sre_parse.SubPattern) -> str:
        self.groups = {}
        return self._seq(parsed)

    def _seq(self, nodes: Any) -> str:
        return "".join(self._node(op, av) for op, av in nodes)

    def _node(self, op: Any, av: Any) -> str:
        if op is sre_constants.LITERAL:
            return chr(av)
        if op is sre_constants.NOT_LITERAL:
            return self._pick(lambda c: ord(c) != av)
        if op is sre_constants.ANY:
            return self.rnd.choice(_POOL)
        if op is sre_constants.IN:
            return self._char_class(av)
        if op is sre_constants.BRANCH:
            return self._seq(self.rnd.choice(av[1]))
        if op is sre_constants.SUBPATTERN:
            group, _add_flags, _del_flags, sub = av
            text = self._seq(sub)
            if group is not None:
                self.groups[group] = text
            return text
        if op in _REPEATS or (_POSSESSIVE_REPEAT is not None and op is _POSSESSIVE_REPEAT):
            low, high, sub = av
            high = min(high, low + self.repeat_extra)
            return "".join(self._seq(sub) for _ in range(self.rnd.randint(low, high)))
        if _ATOMIC_GROUP is not None and op is _ATOMIC_GROUP:
            return self._seq(av)
        if op is sre_constants.GROUPREF:
            return self.groups.get(av, "")
        # AT (anchors, word boundaries), ASSERT, ASSERT_NOT: nothing to emit.
        return ""

    def _char_class(self, items: list[tuple[Any, Any]]) -> str:
        negate = bool(items) and items[0][0] is sre_constants.NEGATE
        if negate:
            members = items[1:]
            return self._pick(lambda c: not _in_class(c, members))
        choices: list[tuple[int, int]] = []
        for op, av in items:
            if op is sre_constants.LITERAL:
                choices.append((av, av))
            elif op is sre_constants.RANGE:
                choices.append(av)
        if not choices:
            # Only categories left untranslated (should not happen after js_regex).
            return self._pick(lambda c: _in_class(c, items))
        lo, hi = self.rnd.choice(choices)
        return chr(self.rnd.randint(lo, hi))

    def _pick(self, accept) -> str:
        allowed = [c for c in _POOL if accept(c)]
        if allowed:
            return self.rnd.choice(allowed)
        for _ in range(1000):
            c = chr(self.rnd.randint(0x80, 0xFFFF))
            if accept(c):
                return c
        raise ValueError("no character satisfies the character class")


def _in_class(char: str, members: list[tuple[Any, Any]]) -> bool:
    code = ord(char)
    for op, av in members:
        if op is sre_constants.LITERAL and code == av:
            return True
        if op is sre_constants.RANGE and av[0] <= code <= av[1]:
            return True
        if op is sre_constants.CATEGORY and _in_category(char, av):
            return True
    return False


def _in_category(char: str, category: Any) -> bool:
    c = sre_constants
    if category is c.CATEGORY_DIGIT:
        return char.isdigit()
    if category is c.CATEGORY_NOT_DIGIT:
        return not char.isdigit()
    if category is c.CATEGORY_SPACE:
        return char.isspace()
    if category is c.CATEGORY_NOT_SPACE:
        return not char.isspace()
    if category is c.CATEGORY_WORD:
        return char.isalnum() or char == "_"
    if category is c.CATEGORY_NOT_WORD:
        return not (char.isalnum() or char == "_")
    return False
