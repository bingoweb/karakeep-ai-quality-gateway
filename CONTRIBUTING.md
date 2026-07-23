# Contributing

Contributions are welcome, especially reproducible fixes for new Karakeep
versions, model-output edge cases, Turkish normalization, and safer deployment.

## Development setup

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python -m unittest discover -s tests -p 'test_*.py' -v
```

## Change rules

- Keep Karakeep's external response contracts unchanged.
- Keep tag generation to at most two upstream model calls.
- Keep Gemini fallback summary-only.
- Do not add telemetry.
- Do not add real credentials, bookmark content, database files, or logs.
- Prefer small validators tied to a demonstrated failure instead of large,
  speculative prompt rewrites.
- Add regression tests before or with every behavioral fix.
- Preserve update independence; never require patching Karakeep's image.

## Pull requests

A pull request should explain:

- the observed problem;
- the root cause;
- the intended behavioral change;
- compatibility impact;
- tests run;
- rollback considerations.

Use sanitized synthetic fixtures. When a real Karakeep record revealed the
problem, reduce it to the smallest non-sensitive example.

## Code style

- Python 3.11+;
- type hints for public helpers;
- standard library where practical;
- readable functions over abstraction-heavy frameworks;
- no hidden network calls in unit tests.
