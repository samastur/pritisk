"""gunicorn settings for the container.

One process and a few threads: plenty for a household, and SQLite has a
single writer anyway.
"""

bind = "0.0.0.0:8000"
workers = 1
worker_class = "gthread"
threads = 4
accesslog = "-"
errorlog = "-"
