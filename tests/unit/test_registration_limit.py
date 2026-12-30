import pytest
from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient

from mcp_example.middleware.endpoint import RegistrationLimit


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
