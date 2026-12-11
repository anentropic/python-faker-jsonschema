"""Validation helpers shared by the tests."""

from jsonschema import validators


def assert_valid(instance, schema) -> None:
    """
    Validate *instance* against *schema*, including ``format``.

    ``jsonschema.validate`` treats ``format`` as an annotation unless a
    format checker is passed, so a string of the wrong shape would pass.
    The checker comes from the validator for the schema's draft.  Formats
    jsonschema has no checker for (and the OpenAPI-only ones such as
    ``byte``) are not checked.
    """
    cls = validators.validator_for(schema)
    cls.check_schema(schema)
    cls(schema, format_checker=cls.FORMAT_CHECKER).validate(instance)
