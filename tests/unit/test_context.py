"""Tests for Context, depth limiting, and context lifecycle."""

import pytest
from jsonschema import validate

from faker_jsonschema.provider import UnsatisfiableConstraintsError


def _nesting_depth(value) -> int:
    """Containers count one level each: ``1`` is 0, ``[1]`` is 1, ``{"a": [1]}`` is 2."""
    if isinstance(value, dict):
        return 1 + max((_nesting_depth(v) for v in value.values()), default=0)
    if isinstance(value, list):
        return 1 + max((_nesting_depth(v) for v in value), default=0)
    return 0


# ── Context lifecycle ────────────────────────────────────────────────


def test_context_reset_after_from_schema(faker, provider):
    """After from_schema completes, _context is reset to None."""
    faker.from_jsonschema({"type": "string"})
    assert provider._context is None


def test_context_lazy_init_on_direct_method_call(faker, provider):
    """Calling a type method directly lazily inits context via property."""
    provider._context = None
    assert isinstance(faker.jsonschema_string(), str)


def test_context_lazy_init_property(provider):
    """Accessing .context when _context is None creates a default Context."""
    provider._context = None
    ctx = provider.context
    assert ctx is not None
    assert ctx._depth == 0
    assert ctx.max_depth == 5
    assert ctx.max_search == 500
    # reset
    provider._context = None


# ── Depth limiting ───────────────────────────────────────────────────


@pytest.mark.parametrize("max_depth", [1, 2, 3])
def test_from_schema_max_depth_limits_nesting(faker, repeats_for_slow, max_depth):
    """Any-typed values never nest deeper than max_depth."""
    schema = {"type": "object", "properties": {"child": {}}, "required": ["child"]}
    for _ in range(repeats_for_slow * 5):
        result = faker.from_jsonschema(schema, max_depth=max_depth, default_collection_max=4)
        assert _nesting_depth(result) <= max_depth
        validate(result, schema)


def test_from_schema_max_depth_1_flat_types(faker, repeats_for_slow):
    """At max_depth=1, any-typed property values are flat types."""
    schema = {
        "type": "object",
        "properties": {
            "a": {},  # any type
            "b": {},
            "c": {},
        },
        "required": ["a", "b", "c"],
        "additionalProperties": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema, max_depth=1)
        validate(result, schema)
        assert not any(isinstance(v, (dict, list)) for v in result.values())


def test_from_schema_deeply_nested_terminates(faker):
    """Deeply nested schema should still terminate (not infinite loop)."""
    schema = {
        "type": "object",
        "properties": {
            "level1": {
                "type": "object",
                "properties": {
                    "level2": {
                        "type": "object",
                        "properties": {
                            "level3": {
                                "type": "object",
                                "properties": {
                                    "level4": {
                                        "type": "object",
                                        "properties": {
                                            "level5": {
                                                "type": "object",
                                                "properties": {
                                                    "value": {"type": "string"},
                                                },
                                            },
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
    }
    result = faker.from_jsonschema(schema)
    validate(result, schema)


# ── default_collection_max ───────────────────────────────────────────


def test_default_collection_max(faker, repeats_for_slow):
    """default_collection_max limits auto-chosen array size."""
    schema = {
        "type": "array",
        "items": {"type": "integer"},
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema, default_collection_max=5)
        assert isinstance(result, list)
        assert len(result) <= 5


def test_default_collection_max_objects(faker, repeats_for_slow):
    """default_collection_max affects object property count too."""
    schema = {
        "type": "object",
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema, default_collection_max=3)
        assert isinstance(result, dict)
        assert len(result) <= 3


# ── max_search ───────────────────────────────────────────────────────


def test_max_search_parameter(faker):
    """max_search, passed to from_jsonschema, bounds the search for a matching value."""
    schema = {"type": "string", "pattern": "^a$", "minLength": 3}
    with pytest.raises(UnsatisfiableConstraintsError, match="after 10 attempts"):
        faker.from_jsonschema(schema, max_search=10)
