"""Production settings. Every secret comes from the environment."""

from pritisk.settings.base import *  # noqa: F403
from pritisk.settings.env import env_bool, env_list, env_str

SECRET_KEY = env_str("PRITISK_SECRET_KEY")
ALLOWED_HOSTS = env_list("PRITISK_ALLOWED_HOSTS")

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

# Behind a TLS-terminating proxy the request reaches us as plain HTTP,
# and SECURE_SSL_REDIRECT would redirect it forever. Believe the header
# only when a proxy is declared: without one, anybody could send it.
if env_bool("PRITISK_BEHIND_PROXY", default=False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# The container serves its own static files, so it works behind any
# proxy without a shared volume.
MIDDLEWARE = [*MIDDLEWARE]  # noqa: F405
MIDDLEWARE.insert(
    MIDDLEWARE.index("django.middleware.security.SecurityMiddleware") + 1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "pritisk.core.storage.StaticStorage"},
}
