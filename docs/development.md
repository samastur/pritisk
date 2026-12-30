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

To have something to look at, make up a few years of readings. The command
creates the user, prints a login code and refuses to run in production:

```bash
uv run python manage.py seed_demo demo --years 4
```

## Commands

| Purpose | Command |
|---|---|
| Run the tests | `uv run pytest -n auto` |
| Run the browser tests | `uv run pytest -n 4 -m browser` |
| Format | `uv run ruff format .` |
| Lint | `uv run ruff check --fix .` |
| Type check | `uv run ty check` |
| All hooks | `prek run --all-files` |
| Update the API description | `uv run python manage.py export_openapi` |

## Checks

A commit runs the formatter, the linter, the type checker, a check for missing
migrations and the test suite, and ShellCheck looks at the shell scripts. CI runs
the same on every push, then the browser tests, and builds and tries the image.

- Warnings are errors in the test suite. Fix the cause instead of silencing
  the warning.
- The linter rejects missing type annotations and missing docstrings.
- Every migration must be reversible, because rolling a release back migrates
  down. A test migrates each app to zero and back.

## JavaScript

The JavaScript is plain ES modules, served as they are written. There is no
build step and no package manager.

- `core/static/pritisk/js/` holds what every page uses.
- `readings/static/readings/` is the dashboard. `dates.js` and `stats.js` only
  calculate, `charts.js` and `table.js` draw, `api.js` talks to the server and
  `dashboard.js` ties them together.

The content security policy forbids inline scripts and `style` attributes.

The tests in `tests/browser/` run the modules and the pages in real browsers.
They are left out of an ordinary run and of the commit hook, but CI runs them in
all three engines. Install the browsers once, and again when Playwright is
upgraded:

```bash
uv run playwright install chromium firefox webkit
uv run pytest -n 4 -m browser --browser firefox
```

## Settings

`pritisk.settings.dev` is the default, `test` is for the suite and `prod` takes
everything it needs from the environment. A `.env` file in the project folder
is read if there is one; real environment variables win.

## Operations

`pritisk.ops` holds the management commands behind
[deployment](deployment.md): snapshots, the history of releases and rollbacks.
`docker/entrypoint.sh` runs them in the container and `deploy/deploy.sh` on the
server. `tests/deploy/` runs `deploy.sh` against a stand-in for Docker.

With Docker running, try the image with:

```bash
docker build -t pritisk:smoke .
docker/smoke-test.sh pritisk:smoke
```
