import itertools

import pytest
from jsonschema import Draft7Validator, validate

from faker_jsonschema.provider import UnsatisfiableConstraintsError


@pytest.mark.parametrize(
    "schema",
    (
        {},
        {"type": "string"},
        {"type": "number"},
        # example from "petstore-expanded.yml"...
        {
            "allOf": [
                {
                    "type": "object",
                    "required": ["id"],
                    "properties": {
                        "id": {"type": "integer", "format": "int64"},
                    },
                },
                {
                    "type": "object",
                    "required": ["name"],
                    "properties": {
                        "name": {"type": "string"},
                        "tag": {"type": "string"},
                    },
                },
            ]
        },
    ),
)
def test_jsonschema_array_items(faker, repeats_for_slow, schema):
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(items=schema)
        assert isinstance(result, list)
        for item in result:
            validate(item, schema)


@pytest.mark.parametrize(
    "min_items,max_items,unique_items",
    itertools.product((0, 3, 5, 11), (None, 15, 20, 25), (True, False)),
)
def test_jsonschema_array_length(faker, repeats_for_slow, min_items, max_items, unique_items):
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            items={"type": "number"},
            min_items=min_items,
            max_items=max_items,
            unique_items=unique_items,
        )
        assert isinstance(result, list)
        assert len(result) >= min_items
        if max_items is not None:
            assert len(result) <= max_items
        if unique_items:
            # NOTE: set len relies on type: number (not object/array)
            assert len(set(result)) == len(result)


# ── from_schema round-trip tests ─────────────────────────────────────────


def test_from_schema_array_basic(faker, repeats_for_slow):
    """from_schema round trip with array type."""
    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 100},
        "minItems": 1,
        "maxItems": 5,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        validate(result, schema)


def test_from_schema_array_unique_items(faker, repeats_for_slow):
    """from_schema round trip with uniqueItems."""
    schema = {
        "type": "array",
        "items": {"type": "string"},
        "uniqueItems": True,
        "minItems": 2,
        "maxItems": 5,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        validate(result, schema)


def test_from_schema_array_no_items(faker, repeats_for_slow):
    """from_schema round trip without explicit items schema."""
    schema = {
        "type": "array",
        "minItems": 0,
        "maxItems": 3,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) <= 3


def test_jsonschema_array_full_schema_validation(faker, repeats_for_slow):
    """Validate full array against the complete array schema."""
    schema = {
        "type": "array",
        "items": {"type": "number"},
        "minItems": 2,
        "maxItems": 10,
    }
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            items={"type": "number"},
            min_items=2,
            max_items=10,
        )
        validate(result, schema)


# ── Negative / edge-case tests ───────────────────────────────────────


def test_jsonschema_array_negative_min_items(faker):
    with pytest.raises(ValueError, match="minItems must be >= 0"):
        faker.jsonschema_array(min_items=-1)


def test_jsonschema_array_max_lt_min(faker):
    with pytest.raises(ValueError, match="maxItems must be >= minItems"):
        faker.jsonschema_array(min_items=5, max_items=3)


def test_jsonschema_array_empty(faker, repeats_for_slow):
    """minItems=0, maxItems=0 → always empty list."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            items={"type": "string"},
            min_items=0,
            max_items=0,
        )
        assert result == []


# ── uniqueItems edge cases ───────────────────────────────────────────


class TestArrayUniqueItemsEdgeCases:
    """Array uniqueItems edge cases that could hang or produce wrong results."""

    def test_unique_booleans_max_2(self, faker, repeats_for_slow):
        """
        UniqueItems with boolean type (domain size 2).

        With finite-domain sampling, this must always produce exactly
        [True, False] (in some order).
        """
        schema = {
            "type": "array",
            "items": {"type": "boolean"},
            "uniqueItems": True,
            "minItems": 2,
            "maxItems": 2,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 2, f"Expected 2 items, got {len(result)}: {result}"
            assert set(result) == {True, False}, f"Expected {{True, False}}, got {result}"
            validate(result, schema)

    def test_unique_small_enum(self, faker, repeats_for_slow):
        """UniqueItems with small enum domain."""
        schema = {
            "type": "array",
            "items": {"type": "integer", "enum": [1, 2, 3]},
            "uniqueItems": True,
            "minItems": 2,
            "maxItems": 3,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) >= 2
            assert len(set(result)) == len(result)  # all unique
            validate(result, schema)

    def test_unique_bounded_integers(self, faker, repeats_for_slow):
        """
        UniqueItems with bounded integer domain (10 values).

        Finite-domain sampling should always produce distinct values.
        """
        schema = {
            "type": "array",
            "items": {"type": "integer", "minimum": 1, "maximum": 10},
            "uniqueItems": True,
            "minItems": 5,
            "maxItems": 5,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 5
            assert len(set(result)) == 5, f"Expected 5 unique values, got {result}"
            assert all(1 <= x <= 10 for x in result)
            validate(result, schema)

    def test_unique_bounded_integers_multiple_of(self, faker, repeats_for_slow):
        """UniqueItems with bounded integer + multipleOf (domain: 10,20,30,40,50)."""
        schema = {
            "type": "array",
            "items": {
                "type": "integer",
                "minimum": 10,
                "maximum": 50,
                "multipleOf": 10,
            },
            "uniqueItems": True,
            "minItems": 5,
            "maxItems": 5,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 5
            assert set(result) == {10, 20, 30, 40, 50}
            validate(result, schema)

    def test_unique_nullable_booleans(self, faker, repeats_for_slow):
        """UniqueItems with nullable boolean (domain: true, false, null = 3)."""
        schema = {
            "type": "array",
            "items": {"type": "boolean", "nullable": True},
            "uniqueItems": True,
            "minItems": 3,
            "maxItems": 3,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 3, f"Expected 3 items, got {result}"
            # Check uniqueness by converting to set of JsonVal-like wrappers
            assert len({repr(x) for x in result}) == 3, f"Expected 3 unique items, got {result}"

    def test_unique_domain_cap(self, faker, repeats_for_slow):
        """Impossible unique finite-domain requests should raise instead of truncating."""
        schema = {
            "type": "array",
            "items": {"type": "boolean"},
            "uniqueItems": True,
            "minItems": 5,  # impossible to get 5 unique booleans
            "maxItems": 10,
        }
        with pytest.raises(UnsatisfiableConstraintsError):
            faker.from_jsonschema(schema)

    def test_unique_large_integer_range(self, faker, repeats_for_slow):
        """
        UniqueItems with a large bounded integer range (> _FINITE_DOMAIN_MAX).

        Uses the partial Fisher-Yates path, not the enumerate-all path.
        """
        schema = {
            "type": "array",
            "items": {"type": "integer", "minimum": 0, "maximum": 9999},
            "uniqueItems": True,
            "minItems": 200,
            "maxItems": 200,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 200
            assert len(set(result)) == 200, "Expected 200 distinct values"
            assert all(0 <= x <= 9999 for x in result)
            validate(result, schema)

    def test_unique_large_integer_range_high_fill(self, faker):
        """
        Fisher-Yates sampler must succeed for high fill rate.

        Count is a large fraction of the domain.  Run once — deterministic
        enough.
        """
        n = 2000
        schema = {
            "type": "array",
            "items": {"type": "integer", "minimum": 1, "maximum": n},
            "uniqueItems": True,
            "minItems": n - 5,
            "maxItems": n - 5,
        }
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) == n - 5
        assert len(set(result)) == n - 5

    def test_unique_large_integer_range_multiple_of(self, faker, repeats_for_slow):
        """Large integer range with multipleOf (domain: 0,5,10,...,9995)."""
        schema = {
            "type": "array",
            "items": {"type": "integer", "minimum": 0, "maximum": 9999, "multipleOf": 5},
            "uniqueItems": True,
            "minItems": 100,
            "maxItems": 100,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, list)
            assert len(result) == 100
            assert len(set(result)) == 100
            assert all(x % 5 == 0 for x in result)
            validate(result, schema)

    @pytest.mark.parametrize(
        "items",
        [
            {"type": "integer"},
            {"type": "integer", "minimum": 0},
            {"type": "integer", "maximum": 0},
        ],
        ids=["unbounded", "min-only", "max-only"],
    )
    def test_unique_integers_without_both_bounds_respect_min_items(
        self, faker, repeats_for_slow, items
    ):
        """UniqueItems with a half- or un-bounded integer schema still meets minItems."""
        schema = {"type": "array", "items": items, "uniqueItems": True, "minItems": 3}
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert len(result) >= 3
            validate(result, schema)

    def test_unique_bounded_integers_respect_max_contains(self, faker, repeats_for_slow):
        """Sampled unique integers must not push the contains count past maxContains."""
        schema = {
            "type": "array",
            "items": {"type": "integer", "minimum": 0, "maximum": 1000},
            "contains": {"type": "integer", "minimum": 0, "maximum": 100},
            "maxContains": 1,
            "uniqueItems": True,
            "minItems": 5,
            "maxItems": 5,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            validate(result, schema)

    @pytest.mark.parametrize(
        "items",
        [
            {"type": "integer", "minimum": 1, "exclusiveMaximum": 3.5},
            {"type": "integer", "exclusiveMinimum": 0.5, "maximum": 3},
            {"type": "integer", "minimum": 1, "exclusiveMinimum": -10, "maximum": 3},
            {"type": "integer", "exclusiveMinimum": 0, "maximum": 30, "exclusiveMaximum": 3.2},
        ],
    )
    def test_unique_integer_domain_bounds(self, faker, repeats_for_slow, items):
        """Fractional exclusive bounds and the tighter of two bounds give the domain {1, 2, 3}."""
        schema = {"type": "array", "items": items, "uniqueItems": True, "minItems": 3}
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert sorted(result) == [1, 2, 3]
            validate(result, schema)

    def test_sample_unique_from_integer_range_direct(self, faker):
        """Unit test for _sample_unique_from_integer_range helper."""
        from faker_jsonschema.provider import JSONSchemaProvider, JsonVal

        provider = faker.providers[0]
        assert isinstance(provider, JSONSchemaProvider)

        # Basic: sample 5 unique values from [0, 99]
        result = provider._sample_unique_from_integer_range(0, 99, 1, 5, set())
        assert result is not None
        assert len(result) == 5
        assert len(set(result)) == 5
        assert all(0 <= v <= 99 for v in result)

        # With exclusions
        excluded = {JsonVal(0), JsonVal(1), JsonVal(2)}
        result2 = provider._sample_unique_from_integer_range(0, 4, 1, 2, excluded)
        assert result2 is not None
        assert len(result2) == 2
        assert all(v in {3, 4} for v in result2)

        # Infeasible: more requested than available after exclusions
        result3 = provider._sample_unique_from_integer_range(0, 2, 1, 3, {JsonVal(1)})
        assert result3 is None  # only 2 left (0 and 2), can't pick 3

        # multipleOf step
        result4 = provider._sample_unique_from_integer_range(0, 20, 5, 4, set())
        assert result4 is not None
        assert len(result4) == 4
        assert all(v % 5 == 0 and 0 <= v <= 20 for v in result4)


# ── prefixItems / additionalItems ────────────────────────────────────


def test_prefix_items_basic(faker, repeats_for_slow):
    """PrefixItems with different types for each position."""
    schema = {
        "type": "array",
        "prefixItems": [
            {"type": "string"},
            {"type": "integer"},
            {"type": "boolean"},
        ],
        "items": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) == 3
        assert isinstance(result[0], str)
        assert isinstance(result[1], int) and not isinstance(result[1], bool)
        assert isinstance(result[2], bool)
        validate(result, schema)


def test_prefix_items_with_additional(faker, repeats_for_slow):
    """PrefixItems with items schema for additional items."""
    schema = {
        "type": "array",
        "prefixItems": [
            {"type": "string"},
            {"type": "integer"},
        ],
        "items": {"type": "boolean"},
        "minItems": 4,
        "maxItems": 6,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert 4 <= len(result) <= 6
        assert isinstance(result[0], str)
        assert isinstance(result[1], int) and not isinstance(result[1], bool)
        for item in result[2:]:
            assert isinstance(item, bool)
        validate(result, schema)


def test_prefix_items_direct(faker, repeats_for_slow):
    """Direct call with prefix_items."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            prefix_items=[
                {"type": "number"},
                {"type": "string"},
            ],
            min_items=2,
            max_items=2,
        )
        assert isinstance(result, list)
        assert len(result) == 2
        assert isinstance(result[0], (int, float))
        assert isinstance(result[1], str)


def test_empty_prefix_items_with_items_false(faker, repeats_for_slow):
    """PrefixItems with items: false and matching minItems."""
    schema = {
        "type": "array",
        "prefixItems": [{"type": "string"}, {"type": "integer"}],
        "items": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) == 2
        assert isinstance(result[0], str)
        assert isinstance(result[1], int) and not isinstance(result[1], bool)
        validate(result, schema)


def test_additional_items_false(faker, repeats_for_slow):
    """additionalItems: false with prefixItems → exactly N items."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            prefix_items=[
                {"type": "string"},
                {"type": "integer"},
            ],
            additional_items=False,
            min_items=2,
            max_items=2,
        )
        assert isinstance(result, list)
        assert len(result) == 2


def test_additional_items_schema(faker, repeats_for_slow):
    """AdditionalItems as schema → extra items match that schema."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            prefix_items=[
                {"type": "string"},
            ],
            additional_items={"type": "boolean"},
            min_items=3,
            max_items=5,
        )
        assert isinstance(result, list)
        assert len(result) >= 3
        assert isinstance(result[0], str)
        for item in result[1:]:
            assert isinstance(item, bool)


def test_additional_items_from_jsonschema(faker, repeats_for_slow):
    """Draft-04 list-form items + additionalItems via from_jsonschema round-trip."""
    schema = {
        "type": "array",
        "items": [{"type": "string"}, {"type": "integer"}],
        "additionalItems": {"type": "boolean"},
        "minItems": 4,
        "maxItems": 5,
    }
    v = Draft7Validator(schema)
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert 4 <= len(result) <= 5
        assert isinstance(result[0], str)
        assert isinstance(result[1], int) and not isinstance(result[1], bool)
        for item in result[2:]:
            assert isinstance(item, bool)
        v.validate(result)


def test_additional_items_false_from_jsonschema(faker, repeats_for_slow):
    """Draft-04 list-form items + additionalItems: false → exactly prefix length."""
    schema = {
        "type": "array",
        "items": [{"type": "string"}, {"type": "integer"}],
        "additionalItems": False,
    }
    v = Draft7Validator(schema)
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) == 2
        assert isinstance(result[0], str)
        assert isinstance(result[1], int) and not isinstance(result[1], bool)
        v.validate(result)


def test_array_zero_max_items(faker, repeats_for_slow):
    """maxItems: 0 should always produce empty array."""
    schema = {
        "type": "array",
        "items": {"type": "integer"},
        "maxItems": 0,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert result == []
        validate(result, schema)


# ── contains / minContains / maxContains ─────────────────────────────


def test_contains_basic(faker, repeats_for_slow):
    """Contains → at least one item matches."""
    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 100},
        "contains": {"type": "integer", "minimum": 50, "maximum": 100},
        "minItems": 3,
        "maxItems": 10,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert any(isinstance(x, int) and x >= 50 for x in result)
        validate(result, schema)


def test_min_contains(faker, repeats_for_slow):
    """MinContains → at least N items match contains."""
    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 100},
        "contains": {"type": "integer", "minimum": 50, "maximum": 100},
        "minContains": 3,
        "minItems": 5,
        "maxItems": 15,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        matching = sum(1 for x in result if isinstance(x, int) and x >= 50)
        assert matching >= 3
        validate(result, schema)


def test_contains_direct(faker, repeats_for_slow):
    """Direct call with contains."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_array(
            items={"type": "string"},
            contains={"type": "string", "minLength": 10},
            min_items=3,
            max_items=10,
        )
        assert isinstance(result, list)
        # At least one string with length >= 10
        assert any(isinstance(x, str) and len(x) >= 10 for x in result)


def test_contains_with_tight_constraints(faker, repeats_for_slow):
    """
    Contains with minContains is now planned upfront, not best-effort.

    With upfront contains planning, we generate the required number of
    contains-matching items first, then fill remaining slots. This should
    reliably satisfy minContains every time.
    """
    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 100},
        "contains": {"type": "integer", "minimum": 90, "maximum": 100},
        "minContains": 2,
        "minItems": 5,
        "maxItems": 20,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        matching = sum(1 for x in result if isinstance(x, int) and 90 <= x <= 100)
        assert matching >= 2, f"Expected >= 2 contains matches, got {matching} in {result}"
        validate(result, schema)


def test_contains_tight_maxitems_equals_mincontains(faker, repeats_for_slow):
    """When maxItems == minContains, every item must match contains."""
    schema = {
        "type": "array",
        "contains": {"type": "string", "minLength": 5},
        "minContains": 3,
        "minItems": 3,
        "maxItems": 3,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) == 3
        matching = sum(1 for x in result if isinstance(x, str) and len(x) >= 5)
        assert matching >= 3, f"Expected all 3 items to match contains, got {matching}: {result}"
        validate(result, schema)


def test_contains_with_maxcontains(faker, repeats_for_slow):
    """
    MaxContains limits how many items match the contains schema.

    Uses a high-overlap scenario (items 0-100, contains 90-100) to
    verify the generation loop actively rejects excess contains matches
    rather than relying on post-hoc fixup.
    """
    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 100},
        "contains": {"type": "integer", "minimum": 90, "maximum": 100},
        "minContains": 1,
        "maxContains": 2,
        "minItems": 5,
        "maxItems": 10,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        matching = sum(1 for x in result if isinstance(x, int) and 90 <= x <= 100)
        assert matching >= 1, f"Expected >= 1 match, got {matching}: {result}"
        assert matching <= 2, f"Expected <= 2 matches, got {matching}: {result}"
        validate(result, schema)


def test_max_contains_when_most_items_match_contains(faker, repeats_for_slow):
    """Once maxContains is used up, fill the array with items that don't match contains."""
    schema = {
        "type": "array",
        "items": {"type": "integer"},
        "contains": {"type": "integer", "minimum": 100},
        "minContains": 2,
        "maxContains": 3,
        "minItems": 4,
        "maxItems": 6,
    }
    for _ in range(repeats_for_slow):
        validate(faker.from_jsonschema(schema), schema)


def test_contains_disjoint_from_items(faker, repeats_for_slow):
    """
    Contains schema is disjoint from items.

    Items generated from contains schema still appear in the array.

    Note: in JSON Schema, items validates ALL items, so if contains
    and items are truly disjoint, it's unsatisfiable. Here we use
    contains as a subset of items (strings with minLength).
    """
    schema = {
        "type": "array",
        "items": {"type": "string"},
        "contains": {"type": "string", "minLength": 20},
        "minContains": 2,
        "minItems": 5,
        "maxItems": 10,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert all(isinstance(x, str) for x in result)
        long_strings = sum(1 for x in result if len(x) >= 20)
        assert long_strings >= 2, f"Expected >= 2 long strings, got {long_strings}: {result}"
        validate(result, schema)


def test_contains_without_items(faker, repeats_for_slow):
    """Contains without items — heterogeneous array with some matching items."""
    schema = {
        "type": "array",
        "contains": {"type": "integer", "minimum": 100, "maximum": 200},
        "minContains": 3,
        "minItems": 5,
        "maxItems": 10,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, list)
        assert len(result) >= 5
        matching = sum(1 for x in result if isinstance(x, int) and 100 <= x <= 200)
        assert matching >= 3, f"Expected >= 3 matching ints, got {matching}: {result}"


def test_array_max_items_is_reachable(faker, repeats_for_fast):
    """``maxItems`` is inclusive, so arrays of exactly that length must appear."""
    lengths = {
        len(faker.jsonschema_array(items={"type": "integer"}, min_items=0, max_items=1))
        for _ in range(repeats_for_fast)
    }
    assert lengths == {0, 1}


def test_array_reproducible_under_faker_seed():
    """Arrays (including the order of contains items) follow Faker's seed."""
    from faker import Faker

    from faker_jsonschema.provider import JSONSchemaProvider

    schema = {
        "type": "array",
        "items": {"type": "integer", "minimum": 0, "maximum": 1000},
        "contains": {"type": "integer", "minimum": 0, "maximum": 10},
        "minItems": 5,
        "maxItems": 8,
    }

    def generate(seed: int) -> list[object]:
        fake = Faker()
        fake.add_provider(JSONSchemaProvider)
        fake.seed_instance(seed)
        return [fake.from_jsonschema(schema) for _ in range(5)]

    assert generate(99) == generate(99)


@pytest.mark.parametrize(
    "items",
    [
        {"type": "string", "pattern": "^a$", "minLength": 3},
        {"$ref": "#/$defs/missing"},
    ],
)
def test_array_unsatisfiable_items_with_min_items_raises(faker, items):
    """When no item can be generated, minItems can't be met: raise, don't return []."""
    with pytest.raises(UnsatisfiableConstraintsError):
        faker.from_jsonschema({"type": "array", "items": items, "minItems": 2})
