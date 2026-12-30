from urllib.parse import urlsplit

from starlette.datastructures import Headers
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp

# Client registration needs no sign-in and is stored, so keep each one small.
_MAX_REGISTRATION_BYTES = 16 * 1024


class RegistrationLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] != "/register":
            await self.app(scope, receive, send)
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
