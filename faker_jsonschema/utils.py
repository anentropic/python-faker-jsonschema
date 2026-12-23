import math
from decimal import Decimal
from typing import Final

from faker_jsonschema._compat import override


def _validate_numeric(op, other):
    # TODO: alternatively `return NotImplemented`
    if not isinstance(other, (int, float, Decimal)):
        raise TypeError(f"'{op}' not supported between instances of 'int' and '{type(other)}'")


class IntInf(int):
    """
    Unbounded integer for hypothesis `max_examples` setting.

    Passes `isinstance(intinf, int)` and basic comparison checks.

    For a more comprehensive implementation see:
    https://github.com/NeilGirdhar/extended_int
    (but that one does not pass an isinstance(int) check)
    """

    def __init__(self):
        pass

    @override
    def __str__(self):
        return "inf"

    @override
    def __repr__(self):
        return "IntInf()"

    @override
    def __eq__(self, other):
        _validate_numeric("==", other)
        return other == math.inf

    @override
    def __gt__(self, other):
        _validate_numeric(">", other)
        return not other == math.inf

    @override
    def __lt__(self, other):
        _validate_numeric("<", other)
        return False

    @override
    def __ge__(self, other):
        _validate_numeric(">=", other)
        return True

    @override
    def __le__(self, other):
        _validate_numeric("<=", other)
        return other == math.inf

    @override
    def __add__(self, other):
        _validate_numeric("+", other)
        return math.inf

    @override
    def __sub__(self, other):
        _validate_numeric("-", other)
        return math.inf

    @override
    def __mul__(self, other):
        _validate_numeric("*", other)
        return math.inf

    def __div__(self, other):
        _validate_numeric("/", other)
        return math.inf

    @override
    def __mod__(self, other):
        _validate_numeric("%", other)
        return int(math.inf.__mod__(other))

    # def __rmod__(self, other):
    #     _validate_numeric("%", other)
    #     return int(math.inf.__rmod__(other))


intinf: Final = IntInf()
