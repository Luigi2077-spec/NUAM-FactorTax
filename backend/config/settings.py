
"""Configuración de FactorTax (Django 5.2 LTS).

Los valores sensibles vienen del archivo .env en la raíz del repositorio.
NUNCA escribir contraseñas ni claves directamente en este archivo.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR.parent / ".env")


def env(nombre, defecto=None):
    return os.environ.get(nombre, defecto)


SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    "clave-solo-para-desarrollo-no-usar-en-produccion",
)

DEBUG = env("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = [
    h.strip()
    for h in env(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1",
    ).split(",")
    if h.strip()
]


INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "apps.core",
    "apps.cuentas",
    "apps.calificaciones",
    "apps.cargas",
    "apps.auditoria",
]


MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"


TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]


# --- PostgreSQL: datos relacionales ---

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "factortax"),
        "USER": env("POSTGRES_USER", "factortax"),
        "PASSWORD": env("POSTGRES_PASSWORD", ""),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
    }
}


# --- MongoDB: bitácora de auditoría ---

MONGO = {
    "host": env("MONGO_HOST", "localhost"),
    "port": int(env("MONGO_PORT", "27017")),
    "username": env("MONGO_APP_USER", ""),
    "password": env("MONGO_APP_PASSWORD", ""),
    "db": env("MONGO_DB", "factortax_auditoria"),
    "auth_source": env(
        "MONGO_AUTH_SOURCE",
        "factortax_auditoria",
    ),
}


# --- Redis: contadores de peticiones y bloqueo de login ---

REDIS = {
    "host": env("REDIS_HOST", "localhost"),
    "port": int(env("REDIS_PORT", "6379")),
    "password": env("REDIS_PASSWORD", ""),
}


# --- Usuarios y contraseñas ---

AUTH_USER_MODEL = "cuentas.Usuario"


AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),
        "OPTIONS": {
            "user_attributes": ("email", "nombre", "rut"),
        },
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),
        "OPTIONS": {
            "min_length": 16,
        },
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "CommonPasswordValidator"
        ),
    },
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "NumericPasswordValidator"
        ),
    },
    {
        "NAME": (
            "apps.cuentas.validators."
            "ComplejidadPasswordValidator"
        ),
    },
]


# --- API REST ---

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),

    # CP-SEC-10: errores inesperados sin información sensible.
    "EXCEPTION_HANDLER": (
        "apps.core.excepciones.manejador_excepciones"
    ),

    # Límite de 100 peticiones por minuto por token de corredor.
    # La clase verifica las rutas, métodos y roles permitidos.
    "DEFAULT_THROTTLE_CLASSES": (
        "apps.core.throttling.LimiteCorredorThrottle",
    ),
}


# --- Autenticación JWT ---

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(hours=8),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}


# --- CORS ---

CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in env(
        "CORS_ALLOWED_ORIGINS",
        (
            "http://localhost:5500,"
            "http://127.0.0.1:5500,"
            "http://localhost:5173"
        ),
    ).split(",")
    if o.strip()
]
CORS_EXPOSE_HEADERS = ["Retry-After"]


# --- Cabeceras básicas de seguridad ---

X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SESSION_COOKIE_HTTPONLY = True


# --- Idioma y zona horaria ---

LANGUAGE_CODE = "es-cl"
TIME_ZONE = "America/Santiago"
USE_I18N = True
USE_TZ = True


STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
