import pytest
from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from mcp_example.config.settings import load_settings
from mcp_example.middleware.endpoint import RegistrationLimit
from mcp_example.server import create_http_app


async def _accept(scope, receive, send):
    await PlainTextResponse("created", status_code=201)(scope, receive, send)


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def register(clock):
    app = RegistrationLimit(_accept, clock=clock)

    def post(ip="10.0.0.1"):
        return TestClient(app, client=(ip, 5000)).post("/register", content=b"{}")

    return post


def test_one_address_is_limited_per_minute(register):
    assert [register().status_code for _ in range(10)] == [201] * 10
    rejected = register()
    assert rejected.status_code == 429
    assert rejected.headers["Retry-After"] == "60"
    assert register("10.0.0.2").status_code == 201


def test_limit_resets_after_a_minute(register, clock):
    for _ in range(11):
        register()
    clock.now = 59.0
    assert register().status_code == 429
    clock.now = 60.0
    assert register().status_code == 201


def test_all_addresses_together_are_limited(register):
    """Many addresses cannot fill the client store faster than one global rate."""
    statuses = [register(f"10.0.{n}.1").status_code for n in range(61)]
    assert statuses == [201] * 60 + [429]


def test_other_requests_are_not_counted(register, clock):
    app = RegistrationLimit(_accept, clock=clock)
    client = TestClient(app)
    for _ in range(20):
        assert client.post("/mcp").status_code == 201
        assert client.options("/register").status_code == 201


def test_limits_are_configurable(clock):
    app = RegistrationLimit(_accept, per_address=1, total=2, clock=clock)

    def post(ip):
        return TestClient(app, client=(ip, 5000)).post("/register").status_code

    assert [post("10.0.0.1"), post("10.0.0.1")] == [201, 429]
    assert [post("10.0.0.2"), post("10.0.0.3")] == [201, 429]


def test_limits_come_from_the_environment(oauth_env, monkeypatch):
    monkeypatch.setenv("MCP_REGISTER_LIMIT_PER_IP", "1")
    body = {"redirect_uris": ["http://localhost:1234/callback"]}
    with TestClient(create_http_app(), base_url=load_settings().base_url) as client:
        assert client.post("/register", json=body).status_code == 201
        assert client.post("/register", json=body).status_code == 429


@pytest.mark.parametrize("name", ["MCP_REGISTER_LIMIT_PER_IP", "MCP_REGISTER_LIMIT_TOTAL"])
@pytest.mark.parametrize("value", ["0", "-1", "ten"])
def test_invalid_limit_stops_the_server(oauth_env, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        load_settings()
