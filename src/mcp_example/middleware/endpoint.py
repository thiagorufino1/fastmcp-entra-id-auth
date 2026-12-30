import time
from collections import Counter
from collections.abc import Callable
from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp

from ..observability.logging_config import get_logger

# Client registration needs no sign-in and is stored, so limit its size and rate
# (RFC 7591, section 3). The counters are per process: the server runs one instance.
_MAX_REGISTRATION_BYTES = 16 * 1024
_WINDOW_SECONDS = 60

_logger = get_logger("mcp_example.middleware.endpoint")


class RegistrationLimit:
    def __init__(
        self,
        app: ASGIApp,
        per_address: int = 10,
        total: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.app = app
        self.per_address = per_address
        self.total = total
        self.clock = clock
        self.window_start = clock()
        # Never holds more than `total` addresses.
        self.accepted: Counter[str] = Counter()

    def _allow(self, address: str) -> bool:
        now = self.clock()
        if now - self.window_start >= _WINDOW_SECONDS:
            self.window_start = now
            self.accepted.clear()
        if self.accepted[address] >= self.per_address or self.accepted.total() >= self.total:
            return False
        self.accepted[address] += 1
        return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/register":
            await self.app(scope, receive, send)
            return
        if scope["method"] == "POST" and not self._allow((scope.get("client") or ("",))[0]):
            _logger.warning("auth.registration.rate_limited")
            response = PlainTextResponse(
                "Too many requests",
                status_code=429,
                headers={"Retry-After": str(_WINDOW_SECONDS)},
            )
            await response(scope, receive, send)
            return
        # Read before the app does: a chunked body announces no length.
        messages = []
        size = 0
        while True:
            message = await receive()
            messages.append(message)
            size += len(message.get("body", b""))
            if size > _MAX_REGISTRATION_BYTES:
                response = PlainTextResponse("Request body too large", status_code=413)
                await response(scope, receive, send)
                return
            if not message.get("more_body", False):
                break

        async def replay():
            return messages.pop(0) if messages else await receive()

        await self.app(scope, replay, send)


class PublicEndpoint:
    def __init__(self, app: ASGIApp, base_url: str):
        self.app = app
        url = urlsplit(base_url)
        self.hosts = {url.netloc.lower()}
        self.secure = url.scheme == "https"
        if not self.secure:
            suffix = f":{url.port}" if url.port else ""
            self.hosts.update(h + suffix for h in ("localhost", "127.0.0.1", "[::1]"))
        self.origins = {f"{url.scheme}://{host}" for host in self.hosts}

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Probes reach the container by IP, without TLS or a token. Nothing else is exempt.
            if scope["path"] == "/health" and scope["method"] in {"GET", "HEAD"}:
                await JSONResponse({"status": "ok"})(scope, receive, send)
                return
            headers = Headers(scope=scope)
            hosts = headers.getlist("host")
            origins = headers.getlist("origin")
            if (
                len(hosts) != 1
                or hosts[0].lower() not in self.hosts
                or len(origins) > 1
                or (origins and origins[0] not in self.origins)
                or (self.secure and scope["scheme"] != "https")
            ):
                await PlainTextResponse("Forbidden", status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)
