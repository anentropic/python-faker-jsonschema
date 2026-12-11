import itertools
import re

import pytest
from faker import Faker
from jsonschema import validate

from faker_jsonschema.provider import JSONSchemaProvider, UnsatisfiableConstraintsError


@pytest.fixture()
def properties():
    return {
        "any": {},
        "str": {"type": "string"},
        "num": {"type": "number"},
        # example from "petstore-expanded.yml"...
        "petstore": {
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
    }


# ── Existing tests ───────────────────────────────────────────────────


def test_jsonschema_object_properties(faker, repeats_for_slow, properties):
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties=properties,
            required=list(properties.keys()),
            additional_properties=False,
        )
        assert isinstance(result, dict)
        for key, val in result.items():
            validate(val, properties[key])


@pytest.mark.parametrize(
    "min_properties,max_properties,additional_properties",
    itertools.product((0, 3, 5, 11), (None, 15, 20, 25), (True, False)),
)
def test_jsonschema_object_length(
    faker, repeats_for_slow, min_properties, max_properties, additional_properties
):
    for _ in range(repeats_for_slow):
        if not additional_properties and min_properties > 0:
            with pytest.raises(UnsatisfiableConstraintsError):
                faker.jsonschema_object(
                    min_properties=min_properties,
                    max_properties=max_properties,
                    additional_properties=additional_properties,
                )
            continue

        result = faker.jsonschema_object(
            min_properties=min_properties,
            max_properties=max_properties,
            additional_properties=additional_properties,
        )
        assert isinstance(result, dict)
        assert len(result) >= min_properties

        schema = {
            key: val
            for key, val in (
                ("type", "object"),
                ("minProperties", min_properties),
                ("maxProperties", max_properties),
                ("additionalProperties", additional_properties),
            )
            if val is not None
        }
        validate(result, schema)


@pytest.mark.parametrize(
    "required",
    (
        list(comb)
        for i in range(1, 5)
        for comb in itertools.combinations(["any", "str", "num", "petstore"], i)
    ),
)
def test_jsonschema_object_required(faker, properties, required):
    result = faker.jsonschema_object(
        properties=properties,
        required=required,
        additional_properties=False,
    )
    assert isinstance(result, dict)
    assert all(key in result for key in required)
    schema = {
        key: val
        for key, val in (
            ("type", "object"),
            ("properties", properties),
            ("required", required),
            ("additionalProperties", False),
        )
        if val is not None
    }
    validate(result, schema)


@pytest.mark.parametrize(
    "property_names",
    (
        {"pattern": "^[a-zA-Z0-9\\.\\-_]+$"},
        {"pattern": "[\\w\\.-]+@[\\w\\.-]+"},
        {"pattern": "^(\\([0-9]{3}\\))?[0-9]{3}-[0-9]{4}$"},
        {"pattern": "^\\w{3}\\d{2,4}$"},
        {"minLength": 3, "maxLength": 5},
        {"minLength": 13, "maxLength": 15},
    ),
)
def test_jsonschema_object_property_names(faker, property_names):
    result = faker.jsonschema_object(
        properties=None,
        property_names=property_names,
        additional_properties=True,
        min_properties=10,
        max_properties=10,
    )
    assert isinstance(result, dict)
    schema = {
        key: val
        for key, val in (
            ("type", "object"),
            ("properties", None),
            ("propertyNames", property_names),
            ("minProperties", 10),
            ("maxProperties", 10),
            ("additionalProperties", True),
        )
        if val is not None
    }
    validate(result, schema)


def test_jsonschema_object_property_names_constrain_pattern_properties(faker):
    """PropertyNames must also constrain keys generated via patternProperties."""
    schema = {
        "type": "object",
        "patternProperties": {
            "^abcdef": {"type": "integer"},
        },
        "propertyNames": {"maxLength": 3},
        "additionalProperties": False,
        "minProperties": 1,
        "maxProperties": 1,
    }

    with pytest.raises(UnsatisfiableConstraintsError):
        faker.from_jsonschema(schema)


# ── Negative / edge-case tests ───────────────────────────────────────


def test_jsonschema_object_negative_min_properties(faker):
    with pytest.raises(ValueError, match="minProperties must be >= 0"):
        faker.jsonschema_object(min_properties=-1)


def test_jsonschema_object_max_lt_min(faker):
    with pytest.raises(ValueError, match="maxProperties must be >= minProperties"):
        faker.jsonschema_object(min_properties=5, max_properties=3)


def test_jsonschema_object_max_lt_required(faker, properties):
    with pytest.raises(UnsatisfiableConstraintsError, match="maxProperties"):
        faker.jsonschema_object(
            properties=properties,
            required=list(properties.keys()),
            max_properties=1,
        )


def test_jsonschema_object_min_eq_max(faker, repeats_for_slow):
    """MinProperties == maxProperties → exact count."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            min_properties=5,
            max_properties=5,
        )
        assert len(result) == 5


def test_jsonschema_object_empty_schema(faker, repeats_for_slow):
    """Empty object schema {} → returns a dict."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object()
        assert isinstance(result, dict)


def test_jsonschema_object_no_properties_no_additional(faker):
    """additionalProperties=False, no properties, minProperties=0 → {}."""
    result = faker.jsonschema_object(
        additional_properties=False,
        min_properties=0,
    )
    assert result == {}


def test_jsonschema_object_required_not_in_properties(faker, repeats_for_slow):
    """Undeclared required keys are unsatisfiable when additionalProperties is false."""
    with pytest.raises(UnsatisfiableConstraintsError):
        faker.from_jsonschema(
            {
                "type": "object",
                "properties": {"a": {"type": "string"}},
                "required": ["a", "b", "c"],
                "additionalProperties": False,
            }
        )


def test_jsonschema_object_large_min_additional_only(faker):
    """Large minProperties with additionalProperties=True, no declared properties."""
    result = faker.jsonschema_object(
        min_properties=20,
        max_properties=20,
    )
    assert len(result) == 20


def test_jsonschema_object_min_satisfiable_with_non_required(faker, repeats_for_slow):
    """
    B1 regression: minProperties > len(required) but <= len(properties).

    Should NOT raise (previously did).
    """
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={
                "a": {"type": "string"},
                "b": {"type": "integer"},
                "c": {"type": "number"},
                "d": {"type": "boolean"},
                "e": {"type": "string"},
            },
            required=["a"],
            additional_properties=False,
            min_properties=3,
            max_properties=5,
        )
        assert len(result) >= 3
        assert len(result) <= 5
        assert "a" in result


# ── additionalProperties as schema ───────────────────────────────────


def test_jsonschema_object_additional_properties_schema(faker, repeats_for_slow):
    """AdditionalProperties as a schema → extra values conform to it."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
        },
        "required": ["name"],
        "additionalProperties": {"type": "integer"},
        "minProperties": 3,
    }
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={"name": {"type": "string"}},
            required=["name"],
            additional_properties={"type": "integer"},
            min_properties=3,
        )
        assert isinstance(result, dict)
        assert "name" in result
        assert isinstance(result["name"], str)
        for key, val in result.items():
            if key != "name":
                assert isinstance(val, int), f"Key {key!r} should be int, got {type(val)}"
        validate(result, schema)


def test_jsonschema_object_additional_properties_respect_unevaluated_properties(faker):
    """Keys validated by additionalProperties must not be removed by unevaluatedProperties."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
        },
        "required": ["name"],
        "additionalProperties": {"type": "integer"},
        "unevaluatedProperties": False,
        "minProperties": 2,
        "maxProperties": 2,
    }

    result = faker.from_jsonschema(schema)
    assert isinstance(result, dict)
    assert "name" in result
    assert len(result) == 2
    validate(result, schema)


def test_jsonschema_object_additional_properties_false_strict(faker, repeats_for_slow):
    """additionalProperties=False → only declared properties appear."""
    props = {"x": {"type": "string"}, "y": {"type": "integer"}}
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties=props,
            required=["x", "y"],
            additional_properties=False,
        )
        assert set(result.keys()) <= {"x", "y"}


# ── patternProperties ────────────────────────────────────────────────


def test_jsonschema_object_pattern_properties(faker, repeats_for_slow):
    """PatternProperties → at least one key matching each pattern."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            pattern_properties={
                "^S_": {"type": "string"},
                "^I_": {"type": "integer"},
            },
            additional_properties=False,
            min_properties=2,
            max_properties=4,
        )
        assert isinstance(result, dict)
        assert len(result) >= 2
        # at least one key matching each pattern should exist
        s_keys = [k for k in result if re.search("^S_", k)]
        i_keys = [k for k in result if re.search("^I_", k)]
        assert len(s_keys) >= 1
        assert len(i_keys) >= 1
        for k in s_keys:
            assert isinstance(result[k], str)
        for k in i_keys:
            assert isinstance(result[k], int)


def test_jsonschema_object_pattern_properties_with_properties(faker, repeats_for_slow):
    """PatternProperties combined with properties."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={"name": {"type": "string"}},
            pattern_properties={"^x_": {"type": "number"}},
            required=["name"],
            additional_properties=False,
            min_properties=2,
        )
        assert "name" in result
        assert isinstance(result["name"], str)
        assert len(result) >= 2


# ── dependentRequired ────────────────────────────────────────────────


def test_jsonschema_object_dependent_required(faker, repeats_for_slow):
    """dependentRequired: presence of trigger guarantees dependent keys."""
    schema = {
        "type": "object",
        "properties": {
            "credit_card": {"type": "string"},
            "billing_address": {"type": "string"},
            "phone": {"type": "string"},
        },
        "required": ["credit_card"],
        "dependentRequired": {
            "credit_card": ["billing_address"],
        },
        "additionalProperties": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties=schema["properties"],
            required=schema["required"],
            dependent_required=schema["dependentRequired"],
            additional_properties=False,
        )
        assert "credit_card" in result
        assert "billing_address" in result
        validate(result, schema)


def test_jsonschema_object_dependent_required_trigger_absent(faker, repeats_for_slow):
    """dependentRequired: trigger key absent → dependent not forced."""
    for _ in range(repeats_for_slow):
        # don't require the trigger key
        result = faker.jsonschema_object(
            properties={
                "credit_card": {"type": "string"},
                "billing_address": {"type": "string"},
            },
            dependent_required={
                "credit_card": ["billing_address"],
            },
            additional_properties=False,
        )
        # if credit_card happens to be present, billing_address must also be
        if "credit_card" in result:
            assert "billing_address" in result


# ── dependentSchemas ─────────────────────────────────────────────────


def test_jsonschema_object_dependent_schemas(faker, repeats_for_slow):
    """dependentSchemas: trigger present → dependent schema properties generated."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={
                "name": {"type": "string"},
            },
            required=["name"],
            dependent_schemas={
                "name": {
                    "type": "object",
                    "required": ["age"],
                    "properties": {
                        "age": {"type": "integer", "minimum": 0, "maximum": 150},
                    },
                },
            },
            additional_properties=False,
        )
        assert "name" in result
        assert "age" in result
        assert isinstance(result["age"], int)
        assert 0 <= result["age"] <= 150


# ── unevaluatedProperties ───────────────────────────────────────────


def test_jsonschema_object_unevaluated_properties_false(faker, repeats_for_slow):
    """unevaluatedProperties: false → no extra properties beyond declared."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={
                "name": {"type": "string"},
                "age": {"type": "integer"},
            },
            required=["name", "age"],
            unevaluated_properties=False,
        )
        assert set(result.keys()) <= {"name", "age"}


def test_jsonschema_object_unevaluated_properties_schema(faker, repeats_for_slow):
    """UnevaluatedProperties as schema → extra values conform to it."""
    for _ in range(repeats_for_slow):
        result = faker.jsonschema_object(
            properties={
                "name": {"type": "string"},
            },
            required=["name"],
            unevaluated_properties={"type": "boolean"},
            min_properties=3,
        )
        assert "name" in result
        assert isinstance(result["name"], str)
        for key, val in result.items():
            if key != "name":
                assert isinstance(val, bool), (
                    f"unevaluated key {key!r} should be bool, got {type(val)}"
                )


# ── if / then / else ─────────────────────────────────────────────────


def test_jsonschema_object_if_then_else_via_from_schema(faker, repeats_for_slow):
    """
    if/then/else at schema level via from_schema.

    Uses structurally different then/else branches, so each result shows
    which branch it took, and that it is the one the ``if`` selects.
    """
    schema = {
        "type": "object",
        "properties": {
            "street_address": {"type": "string"},
            "country": {"type": "string"},
        },
        "required": ["street_address", "country"],
        "if": {"properties": {"country": {"const": "United States of America"}}},
        "then": {
            "properties": {
                "state": {"type": "string"},
                "zip_code": {"type": "integer", "minimum": 10000, "maximum": 99999},
            },
        },
        "else": {
            "properties": {
                "province": {"type": "string"},
                "postal_code": {"type": "string"},
            },
        },
    }
    saw_then = False
    saw_else = False
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        assert "street_address" in result
        assert "country" in result
        then_keys = {"state", "zip_code"} & result.keys()
        else_keys = {"province", "postal_code"} & result.keys()
        if result["country"] == "United States of America":
            saw_then = True
            assert not else_keys, result
        else:
            saw_else = True
            assert not then_keys, result
    assert saw_then, "then-branch was never observed"
    assert saw_else, "else-branch was never observed"


def test_if_then_only(faker, repeats_for_slow):
    """if/then without else."""
    schema = {
        "type": "object",
        "properties": {"x": {"type": "string"}},
        "required": ["x"],
        "if": {"properties": {"x": {"const": "trigger"}}},
        "then": {"properties": {"y": {"type": "integer"}}},
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        assert "x" in result


def test_if_else_only(faker, repeats_for_slow):
    """if/else without then."""
    schema = {
        "type": "object",
        "properties": {"x": {"type": "string"}},
        "required": ["x"],
        "if": {"properties": {"x": {"const": "trigger"}}},
        "else": {"properties": {"z": {"type": "boolean"}}},
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        assert "x" in result


# ── from_schema integration tests ────────────────────────────────────


def test_from_schema_basic_object(faker, repeats_for_slow):
    """from_schema round-trip with a basic object schema."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "age": {"type": "integer", "minimum": 0, "maximum": 150},
        },
        "required": ["name", "age"],
        "additionalProperties": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        assert "name" in result
        assert "age" in result
        validate(result, schema)


def test_from_schema_additional_properties_as_schema(faker, repeats_for_slow):
    """from_schema with additionalProperties as a schema."""
    schema = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
        },
        "required": ["id"],
        "additionalProperties": {"type": "string"},
        "minProperties": 3,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        assert "id" in result
        validate(result, schema)


def test_from_schema_nested_object(faker, repeats_for_slow):
    """from_schema with nested object-in-object."""
    schema = {
        "type": "object",
        "properties": {
            "user": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "email": {"type": "string"},
                },
                "required": ["name", "email"],
                "additionalProperties": False,
            },
            "score": {"type": "number"},
        },
        "required": ["user", "score"],
        "additionalProperties": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        assert "user" in result
        assert isinstance(result["user"], dict)
        assert "name" in result["user"]
        assert "email" in result["user"]
        validate(result, schema)


def test_from_schema_allof_objects(faker, repeats_for_slow):
    """from_schema with allOf containing multiple object schemas."""
    schema = {
        "allOf": [
            {
                "type": "object",
                "required": ["id"],
                "properties": {
                    "id": {"type": "integer"},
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
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        assert "id" in result
        assert "name" in result
        assert isinstance(result["id"], int)
        assert isinstance(result["name"], str)


def test_from_schema_pattern_properties(faker, repeats_for_slow):
    """from_schema with patternProperties."""
    schema = {
        "type": "object",
        "patternProperties": {
            "^S_": {"type": "string"},
        },
        "additionalProperties": False,
        "minProperties": 1,
        "maxProperties": 3,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        for key in result:
            assert re.search("^S_", key), f"Key {key!r} should match pattern ^S_"
            assert isinstance(result[key], str)


# ── anyOf / allOf regression tests ───────────────────────────────────


def test_anyof_multiple_types_including_objects(faker, repeats_for_slow):
    """AnyOf with mixed types (object + string) shouldn't crash (B4 regression)."""
    schema = {
        "anyOf": [
            {
                "type": "object",
                "properties": {"x": {"type": "integer"}},
                "required": ["x"],
            },
            {"type": "string"},
        ]
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, (dict, str))
        if isinstance(result, dict):
            assert "x" in result


def test_allof_two_object_schemas(faker, repeats_for_slow):
    """AllOf with 2 object schemas → merged properties (B5 regression)."""
    schema = {
        "allOf": [
            {
                "type": "object",
                "properties": {"a": {"type": "string"}},
                "required": ["a"],
            },
            {
                "type": "object",
                "properties": {"b": {"type": "integer"}},
                "required": ["b"],
            },
        ]
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)
        assert "a" in result
        assert "b" in result
        assert isinstance(result["a"], str)
        assert isinstance(result["b"], int)


# ── patternProperties edge case ──────────────────────────────────────


def test_jsonschema_object_pattern_properties_unmatchable(faker, repeats_for_slow):
    """Unmatchable patternProperties pattern shouldn't crash."""
    for _ in range(repeats_for_slow):
        # This extremely restrictive pattern may fail to generate a key,
        # which triggers the `except: continue` path in key generation.
        result = faker.jsonschema_object(
            pattern_properties={
                "^very_specific_prefix_[0-9]{10}$": {"type": "string"},
            },
            additional_properties=True,
            min_properties=0,
        )
        assert isinstance(result, dict)


# ── Object generation edge cases ─────────────────────────────────────


class TestObjectEdgeCases:
    """Object generation edge cases and termination checks."""

    def test_dependent_required_beyond_max_properties_is_unsatisfiable(self, faker):
        """Required keys whose dependentRequired closure exceeds maxProperties can't be met."""
        with pytest.raises(UnsatisfiableConstraintsError):
            faker.jsonschema_object(
                properties={
                    "a": {"type": "string"},
                    "b": {"type": "string"},
                    "c": {"type": "string"},
                },
                required=["a"],
                dependent_required={"a": ["b", "c"]},
                max_properties=2,
            )

    def test_optional_dependent_trigger_respects_max_properties(self, faker, repeats_for_slow):
        """An optional trigger whose dependents don't fit is left out, not over-filled."""
        schema = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "c": {"type": "string"},
            },
            "additionalProperties": False,
            "dependentRequired": {"a": ["b", "c"]},
            "minProperties": 2,
            "maxProperties": 2,
        }
        for _ in range(repeats_for_slow):
            validate(faker.from_jsonschema(schema), schema)

    @pytest.mark.parametrize(
        ("dependent_required", "size", "expected"),
        [
            # the only valid object is {b, c}: picking `a` overflows maxProperties
            ({"a": ["b", "c"]}, 2, {"b", "c"}),
            # the only valid object is {b, c, d}: picking `a` (which brings `b`)
            # fits, but then every remaining key overflows, so `a` is a dead end
            ({"a": ["b"], "c": ["d"], "d": ["c"]}, 3, {"b", "c", "d"}),
        ],
    )
    def test_optional_keys_never_pick_a_trigger_that_cannot_fit(
        self, monkeypatch, dependent_required, size, expected
    ):
        """
        Choosing optional keys must not depend on retries to dodge dependentRequired.

        With one attempt per object, every seed has to land on the valid key set.
        """
        monkeypatch.setattr(JSONSchemaProvider, "_OBJECT_ATTEMPTS", 1)
        schema = {
            "type": "object",
            "properties": {key: {"type": "string"} for key in "abcd"[: size + 1]},
            "additionalProperties": False,
            "dependentRequired": dependent_required,
            "minProperties": size,
            "maxProperties": size,
        }
        failures = []
        for seed in range(100):
            fake = Faker()
            fake.add_provider(JSONSchemaProvider)
            fake.seed_instance(seed)
            try:
                result = fake.from_jsonschema(schema)
            except UnsatisfiableConstraintsError as error:
                failures.append((seed, str(error)))
                continue
            validate(result, schema)
            assert set(result) == expected
        assert not failures, f"{len(failures)}/100 seeds failed, e.g. {failures[0]}"

    def test_dependent_required_is_transitive(self, faker, repeats_for_slow):
        """A dependency added by dependentRequired brings its own dependencies."""
        schema = {
            "type": "object",
            "properties": {
                "a": {"type": "string"},
                "b": {"type": "string"},
                "c": {"type": "string"},
            },
            "required": ["a"],
            "additionalProperties": False,
            "dependentRequired": {"b": ["c"], "a": ["b"]},
        }
        for _ in range(repeats_for_slow):
            validate(faker.from_jsonschema(schema), schema)

    def test_pattern_properties_with_hard_pattern(self, faker, repeats_for_slow):
        """Pattern properties with a complex regex should terminate."""
        for _ in range(repeats_for_slow):
            result = faker.jsonschema_object(
                pattern_properties={
                    "^[a-z]{2,4}_[0-9]+$": {"type": "integer"},
                },
                additional_properties=True,
                min_properties=1,
            )
            assert isinstance(result, dict)

    def test_deeply_nested_objects_terminate(self, faker):
        """6 levels of nesting should terminate via max_depth."""
        schema = {
            "type": "object",
            "properties": {
                "l1": {
                    "type": "object",
                    "properties": {
                        "l2": {
                            "type": "object",
                            "properties": {
                                "l3": {
                                    "type": "object",
                                    "properties": {
                                        "l4": {
                                            "type": "object",
                                            "properties": {
                                                "l5": {
                                                    "type": "object",
                                                    "properties": {
                                                        "l6": {
                                                            "type": "object",
                                                            "properties": {
                                                                "val": {"type": "string"}
                                                            },
                                                        }
                                                    },
                                                }
                                            },
                                        }
                                    },
                                }
                            },
                        }
                    },
                }
            },
        }
        # Default max_depth=5, so this 6-level schema should still terminate
        result = faker.from_jsonschema(schema)
        validate(result, schema)
        assert isinstance(result, dict)

    def test_object_additional_properties_schema_with_constraints(self, faker, repeats_for_slow):
        """AdditionalProperties as a constrained schema."""
        schema = {
            "type": "object",
            "properties": {"id": {"type": "integer"}},
            "required": ["id"],
            "additionalProperties": {
                "type": "integer",
                "minimum": 0,
                "maximum": 100,
            },
            "minProperties": 3,
        }
        for _ in range(repeats_for_slow):
            result = faker.from_jsonschema(schema)
            assert isinstance(result, dict)
            assert "id" in result
            for key, val in result.items():
                if key != "id":
                    assert isinstance(val, int)
                    assert 0 <= val <= 100
            validate(result, schema)


# ── Legacy dependencies keyword ──────────────────────────────────────


def test_dependencies_array_form(faker, repeats_for_slow):
    """Legacy dependencies with array values → dependentRequired."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "credit_card": {"type": "integer"},
            "billing_address": {"type": "string"},
        },
        "required": ["name"],
        "dependencies": {
            "credit_card": ["billing_address"],
        },
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        if "credit_card" in result:
            assert "billing_address" in result
        validate(result, schema)


def test_dependencies_schema_form(faker, repeats_for_slow):
    """Legacy dependencies with schema values → dependentSchemas."""
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "credit_card": {"type": "integer"},
        },
        "required": ["name", "credit_card"],
        "dependencies": {
            "credit_card": {
                "properties": {
                    "billing_address": {"type": "string"},
                },
                "required": ["billing_address"],
            }
        },
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        # credit_card is required, so billing_address must be present
        assert "billing_address" in result
        validate(result, schema)


def test_dependencies_mixed(faker, repeats_for_slow):
    """Legacy dependencies with both array and schema values."""
    schema = {
        "type": "object",
        "properties": {
            "a": {"type": "string"},
            "b": {"type": "string"},
            "c": {"type": "integer"},
        },
        "required": ["a", "b"],
        "dependencies": {
            "a": ["b"],  # array form
            "b": {  # schema form
                "properties": {"c": {"type": "integer"}},
                "required": ["c"],
            },
        },
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        assert "b" in result  # a is required, so b must be present
        assert "c" in result  # b is required, so c must be present
        validate(result, schema)


# ── Complex real-world object schemas ────────────────────────────────


def test_schema_with_all_features(faker, repeats_for_slow):
    """Schema combining multiple advanced features."""
    schema = {
        "type": "object",
        "properties": {
            "id": {"type": "integer", "minimum": 1},
            "name": {"type": "string", "minLength": 1, "maxLength": 100},
            "email": {"type": "string", "format": "email"},
            "age": {
                "type": ["integer", "null"],
                "minimum": 0,
                "maximum": 150,
            },
            "tags": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 0,
                "maxItems": 5,
                "uniqueItems": True,
            },
            "metadata": {
                "type": "object",
                "additionalProperties": {"type": "string"},
            },
        },
        "required": ["id", "name"],
        "additionalProperties": False,
    }
    for _ in range(repeats_for_slow):
        result = faker.from_jsonschema(schema)
        assert isinstance(result, dict)
        assert "id" in result
        assert "name" in result
        assert isinstance(result["id"], int)
        assert result["id"] >= 1
        validate(result, schema)
