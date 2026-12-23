import httpx
import pytest
import respx

from gridwatch.producer.http import FetchError, PacedClient, RetryPolicy

URL = "https://api.example.test/v2/price"


class FakeTime:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def make_client(t: FakeTime, interval: float = 0.0, attempts: int = 3) -> PacedClient:
    return PacedClient(
        httpx.Client(),
        {"api.example.test/v2/price": interval},
        retry=RetryPolicy(max_attempts=attempts, base_delay_s=1.0, max_delay_s=60.0),
        sleep=t.sleep,
        clock=t.clock,
    )


@respx.mock
def test_honours_retry_after_then_succeeds() -> None:
    respx.get(URL).mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "17"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    t = FakeTime()
    resp = make_client(t).get_json(URL, {"bzn": "DE-LU"})
    assert resp.body == {"ok": True}
    assert t.sleeps == [17.0]
    assert "bzn=DE-LU" in resp.url


@respx.mock
def test_paces_calls_to_the_same_endpoint() -> None:
    respx.get(URL).mock(return_value=httpx.Response(200, json={}))
    t = FakeTime()
    client = make_client(t, interval=31.0)
    client.get_json(URL, {})
    t.now += 5
    client.get_json(URL, {})
    assert t.sleeps == [26.0]


@respx.mock
def test_gives_up_after_max_attempts_on_503() -> None:
    respx.get(URL).mock(return_value=httpx.Response(503))
    t = FakeTime()
    with pytest.raises(FetchError, match="gave up after 3 attempts: HTTP 503"):
        make_client(t).get_json(URL, {})
    assert len(t.sleeps) == 2


@respx.mock
def test_client_error_is_not_retried() -> None:
    route = respx.get(URL).mock(return_value=httpx.Response(400, text="bad bzn"))
    with pytest.raises(FetchError, match="HTTP 400: bad bzn"):
        make_client(FakeTime()).get_json(URL, {})
    assert route.call_count == 1


@respx.mock
def test_transport_error_is_retried() -> None:
    respx.get(URL).mock(side_effect=[httpx.ConnectError("boom"), httpx.Response(200, json=[1])])
    t = FakeTime()
    assert make_client(t).get_json(URL, {}).body == [1]
    assert len(t.sleeps) == 1
