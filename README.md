# Pritisk

A small web app for tracking blood pressure and pulse over the years. It is
built for a household, not a hospital: a handful of people, one process and
one SQLite file.

## Running it locally

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

## Documentation

- [User guide](docs/user-guide.md): signing in, tokens and managing accounts.
- [API](docs/api.md): adding readings from other programs.
- [Development](docs/development.md): set-up, tests and checks.

## Licence

[MIT](LICENSE)
