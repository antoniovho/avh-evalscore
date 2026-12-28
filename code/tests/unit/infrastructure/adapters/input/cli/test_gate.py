import json
from uuid import UUID

import httpx
import pytest

from evalscore.infrastructure.adapters.input.cli import gate
from evalscore.infrastructure.adapters.input.cli.gate_client import (
    GateClient,
    GateClientError,
    GateWaitTimeout,
)

EVALUATION_ID = UUID("00000000-0000-0000-0000-000000000001")
RUN_ID = "00000000-0000-0000-0000-000000000002"


class Clock:
    now = 0.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def client_for(*responses):
    pending = iter(responses)
    requests = []

    def respond(request):
        requests.append(request)
        status, payload = next(pending)
        return httpx.Response(status, json=payload)

    return httpx.Client(
        base_url="https://evalscore.test", transport=httpx.MockTransport(respond)
    ), requests


@pytest.mark.parametrize(("verdict", "code"), [("PASS", 0), ("FAIL", 1)])
def test_wait_polls_and_returns_server_gate_verdict(verdict, code):
    client, requests = client_for(
        (200, {}),
        (202, {"id": RUN_ID}),
        (200, {"status": "CREATED"}),
        (200, {"status": "RUNNING"}),
        (200, {"status": "COMPLETED"}),
        (200, {"verdict": verdict, "checks": []}),
    )
    clock = Clock()
    result = GateClient(client, monotonic=clock.monotonic, sleep=clock.sleep).execute(
        EVALUATION_ID, wait=True
    )
    assert result.exit_code == code and result.payload["verdict"] == verdict
    assert clock.now == 4
    assert requests[0].url.path.endswith("/gate-policy")
    assert requests[1].content == b""
    assert requests[-1].url.path == f"/v1/evaluation-runs/{RUN_ID}/gate"


def test_no_wait_schedules_with_prompt_override_without_modifying_evaluation():
    client, requests = client_for((200, {}), (202, {"id": RUN_ID}))
    prompt = {"source": "LITELLM", "promptId": "support", "version": 2}
    result = GateClient(client).execute(EVALUATION_ID, prompt_ref=prompt)
    assert result.exit_code == 0 and result.payload["gateChecked"] is False
    assert json.loads(requests[1].content) == {"promptRef": prompt}
    assert [r.method for r in requests] == ["GET", "POST"]


@pytest.mark.parametrize("status", ["FAILED", "CANCELLED"])
def test_failed_or_cancelled_run_never_claims_gate_passed(status):
    client, _ = client_for((200, {}), (202, {"id": RUN_ID}), (200, {"status": status}))
    result = GateClient(client).execute(EVALUATION_ID, wait=True)
    assert result.exit_code == 1 and result.payload["gateChecked"] is False


def test_timeout_is_bounded_and_does_not_cancel_durable_run():
    client, requests = client_for((200, {}), (202, {"id": RUN_ID}), (200, {"status": "RUNNING"}))
    clock = Clock()
    with pytest.raises(GateWaitTimeout, match=RUN_ID):
        GateClient(client, monotonic=clock.monotonic, sleep=clock.sleep).execute(
            EVALUATION_ID, wait=True, timeout=1, poll_interval=10
        )
    assert clock.now == 1
    assert len(requests) == 3


@pytest.mark.parametrize("status", [401, 403, 404, 422, 500, 302])
def test_http_failures_stop_before_scheduling_and_do_not_leak_body(status):
    client, requests = client_for((status, {"detail": "SECRET"}))
    with pytest.raises(GateClientError, match=f"HTTP {status}") as error:
        GateClient(client).execute(EVALUATION_ID)
    assert "SECRET" not in str(error.value)
    assert len(requests) == 1


@pytest.mark.parametrize("payload", [{}, {"id": "not-uuid"}, {"id": None}])
def test_invalid_run_identifiers_fail_closed(payload):
    client, _ = client_for((200, {}), (202, payload))
    with pytest.raises(GateClientError, match="identifier"):
        GateClient(client).execute(EVALUATION_ID)


@pytest.mark.parametrize("status", [None, [], "UNKNOWN"])
def test_unknown_status_fails_closed(status):
    client, _ = client_for((200, {}), (202, {"id": RUN_ID}), (200, {"status": status}))
    with pytest.raises(GateClientError, match="status"):
        GateClient(client).execute(EVALUATION_ID, wait=True)


def test_unknown_gate_verdict_fails_closed():
    client, _ = client_for(
        (200, {}), (202, {"id": RUN_ID}), (200, {"status": "COMPLETED"}), (200, {"verdict": []})
    )
    with pytest.raises(GateClientError, match="verdict"):
        GateClient(client).execute(EVALUATION_ID, wait=True)


@pytest.mark.parametrize("error_type", [httpx.ReadTimeout, httpx.ConnectError])
def test_transport_errors_are_reported_without_credentials(error_type):
    def respond(request):
        raise error_type("SECRET", request=request)

    client = httpx.Client(base_url="https://evalscore.test", transport=httpx.MockTransport(respond))
    with pytest.raises((GateWaitTimeout, GateClientError)) as error:
        GateClient(client).execute(EVALUATION_ID)
    assert "SECRET" not in str(error.value)


@pytest.mark.parametrize("body", [b"not-json", b"[]"])
def test_invalid_response_json_fails_closed(body):
    client = httpx.Client(
        base_url="https://evalscore.test",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body)),
    )
    with pytest.raises(GateClientError):
        GateClient(client).execute(EVALUATION_ID)


@pytest.fixture
def token(monkeypatch):
    monkeypatch.setenv("EVALSCORE_TOKEN", "test-token")


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["--timeout", "0"],
        ["--timeout", "nan"],
        ["--timeout", "text"],
        ["--poll-interval", "-1"],
        ["--prompt-ref", "[]"],
        ["--prompt-ref", "{}"],
        ["--api-url", "ftp://host"],
        ["--api-url", "https://user:secret@host"],
    ],
)
def test_invalid_cli_arguments_fail_before_network(token, arguments):
    argv = ["gate", "--evaluation", str(EVALUATION_ID), *arguments] if arguments else []
    with pytest.raises(SystemExit) as error:
        gate.main(argv)
    assert error.value.code == 2


def test_token_is_required(monkeypatch):
    monkeypatch.delenv("EVALSCORE_TOKEN", raising=False)
    with pytest.raises(SystemExit) as error:
        gate.main(["gate", "--evaluation", str(EVALUATION_ID)])
    assert error.value.code == 2


def test_cli_prints_json_and_sends_token_and_prompt(token, monkeypatch, capsys):
    client, requests = client_for((200, {}), (202, {"id": RUN_ID}))

    def create_client(**kwargs):
        client.headers.update(kwargs["headers"])
        return client

    monkeypatch.setattr(gate.httpx, "Client", create_client)
    prompt = {"source": "LOCAL", "promptId": str(EVALUATION_ID), "version": 2}
    assert (
        gate.main(
            [
                "gate",
                "--evaluation",
                str(EVALUATION_ID),
                "--prompt-ref",
                json.dumps(prompt),
                "--timeout",
                "10",
                "--poll-interval",
                "0.1",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["runId"] == RUN_ID
    assert requests[0].headers["Authorization"] == "Bearer test-token"
    assert json.loads(requests[1].content)["promptRef"] == prompt


@pytest.mark.parametrize(
    ("error", "code"),
    [(GateClientError("failed"), 2), (GateWaitTimeout("timeout"), 3), (KeyboardInterrupt(), 130)],
)
def test_cli_reports_errors_on_stderr(token, monkeypatch, capsys, error, code):
    def execute(*args, **kwargs):
        raise error

    monkeypatch.setattr(GateClient, "execute", execute)
    assert gate.main(["gate", "--evaluation", str(EVALUATION_ID), "--wait"]) == code
    captured = capsys.readouterr()
    assert captured.err and not captured.out


def test_invalid_url_syntax_does_not_echo_input(token, capsys):
    assert (
        gate.main(["gate", "--evaluation", str(EVALUATION_ID), "--api-url", "http://host:SECRET"])
        == 2
    )
    captured = capsys.readouterr()
    assert captured.err.strip() == "Invalid API URL"
    assert not captured.out
