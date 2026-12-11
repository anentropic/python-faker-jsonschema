# faker-jsonschema

[ [Docs](https://anentropic.github.io/python-faker-jsonschema/) ]

`faker-jsonschema` is a [Faker](https://faker.readthedocs.io/) provider that generates random data conforming to a [JSON Schema](https://json-schema.org/).

Pass any JSON Schema dict to `faker.from_jsonschema()` and get back a valid, randomly generated value.

1800+ unit and PBT tests aiming to ensure correctness. Limitations of our strategies are acknowledged in the docs.

## Install

```bash
pip install faker-jsonschema
# or
uv add faker-jsonschema
```

## Usage

```python
from faker import Faker
from faker_jsonschema.provider import JSONSchemaProvider

fake = Faker()
fake.add_provider(JSONSchemaProvider)

schema = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "score": {"type": "integer", "minimum": 0, "maximum": 100},
        "tags": {"type": "array", "items": {"type": "string"}, "maxItems": 3},
    },
    "required": ["name", "score"],
}

print(fake.from_jsonschema(schema))
# {'name': 'Doctor pass describe matter.', 'score': 8}
```

See the [full documentation here](https://anentropic.github.io/python-faker-jsonschema/).

## Acknowledgements

This project exists because I have used [joke2k's Faker lib](https://github.com/joke2k/faker) many times at work and find it an invaluable tool in tests.

JSON Schema has some property specs defined as regex in JS syntax. So we need a way to translate those into Python/PCRE syntax that we can execute. We have vendored a fork of the now unmaintained [`Zac-HD/js-regex`](https://github.com/Zac-HD/js-regex) lib for that purpose, which unlocked that feature for us.

We build random strings from the parsed regex ourselves, so they follow Faker's seed. The test suite uses the brilliant [Hypothesis](https://hypothesis.readthedocs.io/en/latest/) property-based testing library.

## Contributing

See [MAINTAINER.md](MAINTAINER.md) for development setup, common tasks, and release instructions.
