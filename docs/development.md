# Development

## Setting up

`uv` owns the virtual environment and
[prek](https://github.com/j178/prek) runs the pre-commit hooks.

```bash
uv sync
prek install
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

## Commands

| Purpose | Command |
|---|---|
| Run the tests | `uv run pytest -n auto` |
| Format | `uv run ruff format .` |
| Lint | `uv run ruff check --fix .` |
| Type check | `uv run ty check` |
| All hooks | `prek run --all-files` |
| Update the API description | `uv run python manage.py export_openapi` |

## Checks

A commit runs the formatter, the linter, the type checker, a check for missing
migrations and the test suite. CI runs the same on every push.

- Warnings are errors in the test suite. Fix the cause instead of silencing
  the warning.
- The linter rejects missing type annotations and missing docstrings.
- Every migration must be reversible, because rolling a release back migrates
  down. A test migrates each app to zero and back.

## Settings

`pritisk.settings.dev` is the default, `test` is for the suite and `prod` takes
everything it needs from the environment. A `.env` file in the project folder
is read if there is one; real environment variables win.
