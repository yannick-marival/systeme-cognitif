"""Runtime kill switches for offline replay."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
import os
import socket
from typing import Any, Iterator
from unittest.mock import patch


class NetworkAccessForbidden(RuntimeError):
    pass


class CredentialAccessForbidden(RuntimeError):
    pass


SENSITIVE_ENV_NAMES = {
    "EBAY_CLIENT_ID",
    "EBAY_CLIENT_SECRET",
    "YOUTUBE_API_KEY",
    "GITHUB_TOKEN",
    "APIFY_TOKEN",
    "OPENAI_API_KEY",
}


@contextmanager
def network_kill_switch() -> Iterator[dict[str, Any]]:
    attempts: list[str] = []

    def blocked(label: str):
        def inner(*args: Any, **kwargs: Any):
            attempts.append(label)
            raise NetworkAccessForbidden("NETWORK_ACCESS_FORBIDDEN: " + label)
        return inner

    with ExitStack() as stack:
        stack.enter_context(patch("socket.socket.connect", blocked("socket.socket.connect")))
        stack.enter_context(patch("socket.socket.connect_ex", blocked("socket.socket.connect_ex")))
        stack.enter_context(patch("socket.create_connection", blocked("socket.create_connection")))
        stack.enter_context(patch("socket.getaddrinfo", blocked("socket.getaddrinfo")))
        try:
            import requests  # type: ignore
            stack.enter_context(patch.object(requests.sessions.Session, "request", blocked("requests.Session.request")))
        except ImportError:
            pass
        try:
            import httpx  # type: ignore
            stack.enter_context(patch.object(httpx.Client, "request", blocked("httpx.Client.request")))
            stack.enter_context(patch.object(httpx.AsyncClient, "request", blocked("httpx.AsyncClient.request")))
        except ImportError:
            pass
        yield {"attempts": attempts}


@contextmanager
def credential_access_guard() -> Iterator[dict[str, Any]]:
    attempts: list[str] = []
    environ_type = type(os.environ)
    original_getitem = environ_type.__getitem__
    original_getenv = os.getenv

    def guarded_getitem(self: Any, key: str):
        if key in SENSITIVE_ENV_NAMES:
            attempts.append(str(key))
            raise CredentialAccessForbidden("CREDENTIAL_ACCESS_FORBIDDEN: " + str(key))
        return original_getitem(self, key)

    def guarded_getenv(key: str, default: Any = None):
        if key in SENSITIVE_ENV_NAMES:
            attempts.append(str(key))
            raise CredentialAccessForbidden("CREDENTIAL_ACCESS_FORBIDDEN: " + str(key))
        return original_getenv(key, default)

    with patch.object(environ_type, "__getitem__", guarded_getitem), patch("os.getenv", guarded_getenv):
        yield {"attempts": attempts}
