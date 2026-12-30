# Claude Code Instructions

Pritisk is a Django app for tracking blood pressure and pulse. It serves a
household: a few users, one process, one SQLite file. Prefer the simple option
and do not build for scale that will never arrive.

## Stack

Django 6.1, django-ninja, SQLite and Python 3.13. `uv` owns the virtual
environment, `ruff` formats and lints, `ty` checks types, `pytest` runs the
tests and `prek` runs the pre-commit hooks. The front end is plain JavaScript
with no build step.

## Commands

| Purpose | Command |
|---|---|
| Install or sync dependencies | `uv sync` |
| Run the tests | `uv run pytest -n auto` |
| Run one test | `uv run pytest tests/path/test_x.py::test_y` |
| Django management | `uv run python manage.py <command>` |
| Format and lint | `uv run ruff format . && uv run ruff check --fix .` |
| Type check | `uv run ty check` |
| All hooks | `prek run --all-files` |
| Update the API description | `uv run python manage.py export_openapi` |

Never invoke `python`, `pip` or `pytest` directly, always through `uv`.

## Project structure

- `manage.py` - Django entry point
- `src/pritisk/` - application code, one package per app
- `src/pritisk/settings/` - `base`, `dev`, `test` and `prod`
- `tests/` - mirrors `src/pritisk/`
- `docs/` - documentation

Templates and static files live inside the app they belong to.

## Code conventions

- Use Django best practices and follow PEP 8.
- Write docstrings for all functions and classes. Do not write them for objects
  or functions familiar to every experienced practitioner (such as a model's
  Meta class).
- Annotate all code, tests included. Prefer newer type conventions and use the
  most specific type you can: `Any` over `any`, `Sequence` over `list` for
  parameters.
- Keep views simple and move business logic to services.
- Prefer the standard library and existing packages (see `pyproject.toml`) to
  installing new ones. If a new one is needed, suggest only widely used packages
  with an MIT or BSD licence, and say so if the licence is a different one.
- Do not create unused variables. Follow this religiously.
- Put imports at the top of the file, in tests too, unless that would create a
  circular import.
- Make user-facing strings translatable. The app is in English for now.

## Tests

- Use pytest, and write tests for all new and changed code, templates and
  JavaScript included.
- Use fixtures, parametrisation and other pytest features to avoid repetition.
- A task is not finished until the whole suite passes and the hooks report
  nothing.
- Warnings are errors. Fix the cause; never silence one.
- Never use real readings in tests, documentation or commits. The repository is
  public and readings are health data.

## Git

- The main branch is `main`.
- Do not commit unless all tests pass.
- Each commit is a meaningful whole with a short description that says what
  changed and why, not how.
- Never run `git add` without approval or being directed to.
- Never credit yourself in a commit message (no `Co-Authored-By`).

## Documentation

- Write Markdown, wrapped at 80 characters, in British English.
- Do not use emojis, green ticks or red crosses in code or documents.
- Link documents when that makes sense.
- Check and update the documentation with every code change.
