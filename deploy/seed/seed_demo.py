"""Create a demo suite through the Evalscore API, run it and print the outcome.

Standard library only, so it runs inside the API image. Configuration:
API_URL, API_DOCS_URL, DEMO_MODEL (judge model), SEED_TIMEOUT_SECONDS.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request

API_URL = os.environ.get("API_URL", "http://localhost:8080").rstrip("/")
API_DOCS_URL = os.environ.get("API_DOCS_URL", "http://localhost:8080/docs")
DEMO_MODEL = os.environ.get("DEMO_MODEL", "qwen2.5:1.5b")
TIMEOUT_SECONDS = float(os.environ.get("SEED_TIMEOUT_SECONDS", "3600"))
# The local stack runs with AUTH_MOCK_ENABLED: any Bearer value is accepted.
HEADERS = {"Authorization": "Bearer local-demo", "Content-Type": "application/json"}
TERMINAL = {"COMPLETED", "FAILED", "CANCELLED"}

CASES = [
    {
        "input": "In one sentence, how can I change the shipping address of an order?",
        "expectedOutput": (
            "Explain that the address can be changed before dispatch from the order page."
        ),
        "context": ["Shipping addresses can be edited from the order page until dispatch."],
        "tags": ["orders", "shipping"],
    },
    {
        "input": "In one sentence, what is your refund policy for damaged items?",
        "expectedOutput": "Damaged items can be refunded or replaced after a short claim.",
    },
    {
        "input": "In one sentence, can I pay with a gift card and a credit card at the same time?",
        "expectedOutput": "Explain whether split payments are supported.",
    },
]


def call(method: str, path: str, body: object | None = None) -> dict:
    request = urllib.request.Request(
        f"{API_URL}{path}",
        data=json.dumps(body).encode() if body is not None else None,
        headers=HEADERS,
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} failed with {error.code}: {error.read().decode()}")


def has_model_step(trace: object) -> bool:
    if not isinstance(trace, dict) or not isinstance(trace.get("steps"), list):
        return False
    return any(isinstance(step, dict) and step.get("kind") == "MODEL" for step in trace["steps"])


def main() -> None:
    evaluation = call(
        "POST",
        "/v1/evaluations",
        {
            "name": "Demo · customer support",
            "description": "Local demo: LiteLLM proxy target judged by an Ollama model.",
            "target": {"kind": "LITELLM", "profile": "local-gateway", "model": "local-model"},
            "scorecard": {
                "judge": {"profile": "local-judge", "model": DEMO_MODEL},
                "metrics": [
                    {
                        "id": "answer-relevancy",
                        "kind": "ANSWER_RELEVANCY",
                        "threshold": 0.5,
                        "weight": 1,
                        "params": {},
                    }
                ],
            },
            "repetitions": 1,
            "concurrency": 1,
        },
    )
    print(f"evaluation {evaluation['id']}", flush=True)
    for case in CASES:
        call("POST", f"/v1/evaluations/{evaluation['id']}/cases", {"kind": "SINGLE_TURN", **case})
    run = call("POST", f"/v1/evaluations/{evaluation['id']}/runs")
    print(f"run {run['id']} scheduled; waiting for the local models…", flush=True)
    deadline = time.monotonic() + TIMEOUT_SECONDS
    next_progress = time.monotonic() + 30
    while run["status"] not in TERMINAL:
        now = time.monotonic()
        if now > deadline:
            sys.exit(f"run {run['id']} did not finish within {TIMEOUT_SECONDS:.0f} seconds")
        if now >= next_progress:
            elapsed = int(TIMEOUT_SECONDS - (deadline - now))
            print(f"run {run['id']} still {run['status']} ({elapsed}s elapsed)", flush=True)
            next_progress = now + 30
        time.sleep(3)
        run = call("GET", f"/v1/evaluation-runs/{run['id']}")
    print(f"run {run['status']}: {json.dumps(run.get('summary'))}", flush=True)
    has_errors = False
    for result in run.get("results", []):
        usage = result.get("usage", {})
        target_calls = usage.get("target", {}).get("modelCalls", 0)
        judge_calls = usage.get("judge", {}).get("modelCalls", 0)
        trace = call(
            "GET",
            f"/v1/evaluation-runs/{run['id']}/results/{result['id']}/trace",
        )
        target_traced = has_model_step(trace.get("trace"))
        judge_traced = any(
            has_model_step(metric.get("trace")) for metric in trace.get("metricTraces", [])
        )
        error_message = f" error={result['errorMessage']}" if result.get("errorMessage") else ""
        print(
            f"- {result['status']:<7} score={result['score']} "
            f"target_calls={target_calls} "
            f"judge_calls={judge_calls} "
            f"traces=target:{target_traced},judge:{judge_traced}{error_message}",
            flush=True,
        )
        has_errors = has_errors or (
            result["status"] == "ERROR"
            or target_calls < 1
            or judge_calls < 1
            or not target_traced
            or not judge_traced
        )
    print(
        f"API docs: {API_DOCS_URL}  ·  results: GET /v1/evaluation-runs/{run['id']}/results",
        flush=True,
    )
    if run["status"] != "COMPLETED" or has_errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
