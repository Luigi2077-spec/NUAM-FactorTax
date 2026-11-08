"""
Configuración de FactorTax con Django 5.2 LTS.

Los valores sensibles provienen del archivo .env
ubicado en la raíz del repositorio.

Nunca escribir claves directamente en este archivo.
"""

import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(
    BASE_DIR.parent / ".env"
)


def env(nombre, defecto=None):
    """Obtiene una variable de entorno."""

    return os.environ.get(
        nombre,
        defecto,
    )


SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    "clave-solo-para-desarrollo-no-usar-en-produccion",
)

DEBUG = env(
    "DJANGO_DEBUG",
    "1",
) == "1"

ALLOWED_HOSTS = [
    host.strip()
    for host in env(
        "DJANGO_ALLOWED_HOSTS",
        "localhost,127.0.0.1",
    ).split(",")
    if host.strip()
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
        "BACKEND": (
            "django.template.backends.django."
            "DjangoTemplates"
        ),

        "DIRS": [],

        "APP_DIRS": True,

        "OPTIONS": {
            "context_processors": [
                (
                    "django.template.context_processors."
                    "request"
                ),
                (
                    "django.contrib.auth."
                    "context_processors.auth"
                ),
                (
                    "django.contrib.messages."
                    "context_processors.messages"
                ),
            ],
        },
    },
]


# PostgreSQL almacena:
# - usuarios
# - corredores
# - instrumentos
# - cargas
# - calificaciones
# - factores y montos

DATABASES = {
    "default": {
        "ENGINE": (
            "django.db.backends.postgresql"
        ),

        "NAME": env(
            "POSTGRES_DB",
            "factortax",
        ),

        "USER": env(
            "POSTGRES_USER",
            "factortax",
        ),

        "PASSWORD": env(
            "POSTGRES_PASSWORD",
            "",
        ),

        "HOST": env(
            "POSTGRES_HOST",
            "127.0.0.1",
        ),

        "PORT": env(
            "POSTGRES_PORT",
            "5432",
        ),
    },
}


# MongoDB almacena exclusivamente la bitácora.
#
# Django usa el usuario restringido MONGO_APP_USER.
# No utiliza el administrador MONGO_USER.

MONGO = {
    "host": env(
        "MONGO_HOST",
        "127.0.0.1",
    ),

    "port": int(
        env(
            "MONGO_PORT",
            "27018",
        )
    ),

    "username": env(
        "MONGO_APP_USER",
        "",
    ),

    "password": env(
        "MONGO_APP_PASSWORD",
        "",
    ),

    "db": env(
        "MONGO_DB",
        "factortax_auditoria",
    ),

    "auth_source": env(
        "MONGO_AUTH_SOURCE",
        "factortax_auditoria",
    ),
}


# Redis almacena:
# - vistas previas de cargas
# - tokens temporales con TTL de 30 minutos
# - controles temporales de seguridad

REDIS = {
    "host": env(
        "REDIS_HOST",
        "127.0.0.1",
    ),

    "port": int(
        env(
            "REDIS_PORT",
            "6379",
        )
    ),

    "password": env(
        "REDIS_PASSWORD",
        "",
    ),
}


AUTH_USER_MODEL = "cuentas.Usuario"


AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "UserAttributeSimilarityValidator"
        ),

        "OPTIONS": {
            "user_attributes": (
                "email",
                "nombre",
                "rut",
            ),
        },
    },

    {
        "NAME": (
            "django.contrib.auth.password_validation."
            "MinimumLengthValidator"
        ),

        "OPTIONS": {
            "min_length": 12,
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
]


REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        (
            "rest_framework_simplejwt."
            "authentication.JWTAuthentication"
        ),
    ),

    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.IsAuthenticated",
    ),

    "DEFAULT_RENDERER_CLASSES": (
        "rest_framework.renderers.JSONRenderer",
    ),
}


SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=15,
    ),

    "REFRESH_TOKEN_LIFETIME": timedelta(
        hours=8,
    ),

    "ROTATE_REFRESH_TOKENS": True,

    "BLACKLIST_AFTER_ROTATION": True,

    "AUTH_HEADER_TYPES": (
        "Bearer",
    ),
}


CORS_ALLOWED_ORIGINS = [
    origen.strip()
    for origen in env(
        "CORS_ALLOWED_ORIGINS",
        (
            "http://localhost:5500,"
            "http://127.0.0.1:5500,"
            "http://localhost:5173"
        ),
    ).split(",")
    if origen.strip()
]


X_FRAME_OPTIONS = "DENY"

SECURE_CONTENT_TYPE_NOSNIFF = True

SESSION_COOKIE_HTTPONLY = True


LANGUAGE_CODE = "es-cl"

TIME_ZONE = "America/Santiago"

USE_I18N = True

USE_TZ = True


STATIC_URL = "static/"

DEFAULT_AUTO_FIELD = (
    "django.db.models.BigAutoField"
)