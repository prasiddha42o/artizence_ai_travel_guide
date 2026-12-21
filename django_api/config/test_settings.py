from .settings import *  # noqa: F401,F403

SECRET_KEY = "test-secret-key-that-is-at-least-32-bytes-long"

DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
AI_SERVICE_URL = "http://ai-service.test"
AI_SERVICE_KEY = "test-key"
PAYMENTS_MODE = "mock"
PAYMENTS_WEBHOOK_SECRET = "test-webhook-secret"
OTP_CODE_IN_RESPONSE = False
