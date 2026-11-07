"""Conexiones compartidas a MongoDB y Redis. Todos los módulos deben usar estas funciones."""
from functools import lru_cache

import redis
from django.conf import settings
from pymongo import MongoClient


@lru_cache(maxsize=1)
def cliente_mongo():
    c = settings.MONGO
    return MongoClient(
        host=c["host"],
        port=c["port"],
        username=c["username"] or None,
        password=c["password"] or None,
        authSource=c["auth_source"],
        serverSelectionTimeoutMS=2000,
        tz_aware=True,
    )


def bd_mongo():
    """Base de datos MongoDB de la bitácora."""
    return cliente_mongo()[settings.MONGO["db"]]


@lru_cache(maxsize=1)
def cliente_redis():
    c = settings.REDIS
    return redis.Redis(
        host=c["host"],
        port=c["port"],
        password=c["password"] or None,
        db=0,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )
