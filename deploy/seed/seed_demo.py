"""Create a demo suite through the Evalscore API, run it and print the outcome.

Standard library only, so it runs inside the API image. Configuration:
API_URL, API_DOCS_URL, DEMO_MODEL (judge model), SEED_TIMEOUT_SECONDS.
"""

import json
import os
import subprocess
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
EXPERIMENT_TERMINAL = {"COMPLETED", "FAILED"}

CASES = [
    {
        "input": "In one sentence, how can I change the shipping address of an order?",
        "expectedOutput": (
            "Explain that the address can be changed before dispatch from the order page."
        ),
        "variables": {"customerName": "Alex"},
        "context": ["Shipping addresses can be edited from the order page until dispatch."],
        "tags": ["orders", "shipping"],
    },
    {
        "input": "In one sentence, what is your refund policy for damaged items?",
        "expectedOutput": "Damaged items can be refunded or replaced after a short claim.",
        "variables": {"customerName": "Sam"},
    },
    {
        "input": "In one sentence, can I pay with a gift card and a credit card at the same time?",
        "expectedOutput": "Explain whether split payments are supported.",
        "variables": {"customerName": "Taylor"},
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


def wait_for_run(run: dict) -> dict:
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
    return run


def wait_for_experiment(experiment: dict) -> dict:
    deadline = time.monotonic() + TIMEOUT_SECONDS
    while experiment["status"] not in EXPERIMENT_TERMINAL:
        if time.monotonic() > deadline:
            sys.exit(
                f"experiment {experiment['id']} did not finish within {TIMEOUT_SECONDS:.0f} seconds"
            )
        time.sleep(3)
        experiment = call("GET", f"/v1/experiments/{experiment['id']}")
    return experiment


def verify_reliability(evaluation_id: str, run: dict) -> None:
    """Exercise phase 6 with explicitly synthetic annotations, not human evidence."""
    base = f"/v1/evaluation-runs/{run['id']}"
    for k in (1, 2):
        report = call("GET", f"{base}/reliability?k={k}")
        if report["k"] != k or len(report["cases"]) != len(CASES):
            sys.exit("reliability did not include every case")
        for case in report["cases"]:
            if case["attempts"] != 2 or not 0 <= case["passHatK"] <= case["passAtK"] <= 1:
                sys.exit("invalid reliability estimates")
    paths = []
    for result in run["results"]:
        for metric in result["metricScores"]:
            if metric["score"] is None:
                sys.exit("cannot calibrate a demo metric without a judge score")
            path = f"{base}/results/{result['id']}/annotations/{metric['metricId']}"
            body = {
                "passed": metric["passed"],
                "score": metric["score"],
                "comment": "Synthetic demo annotation copied from judge; not human validation.",
            }
            stored = call("PUT", path, body)
            if call("GET", path) != stored:
                sys.exit("annotation did not round-trip")
            paths.append(path)
    report = call("GET", f"{base}/calibration")
    for metric in report["metrics"]:
        if metric["agreement"] != 1 or metric["suggestedAgreement"] != 1:
            sys.exit("identical demo labels must have perfect agreement")
        if metric["annotations"] != len(run["results"]):
            sys.exit("calibration lost demo annotations")
    aggregate = call("GET", f"/v1/evaluations/{evaluation_id}/calibration")
    if aggregate["runIds"] != [run["id"]] or aggregate["metrics"] != report["metrics"]:
        sys.exit("evaluation calibration did not include the annotated run")
    # Replacement must clear omitted label/comment, while retaining a zero score.
    stored = call("PUT", paths[0], {"score": 0})
    if stored["passed"] is not None or stored["score"] != 0 or stored["comment"] is not None:
        sys.exit("annotation replacement did not clear omitted fields")
    call("DELETE", paths[0])
    remaining = call("GET", f"{base}/calibration")["metrics"][0]["annotations"]
    if remaining != len(run["results"]) - 1:
        sys.exit("annotation deletion did not update calibration")
    print("phase 6 verified: pass@1/pass@2, pass^k, annotations and calibration", flush=True)


def verify_cli(evaluation_id: str, prompt_id: str) -> None:
    """Run the installed phase 7 entrypoint against the live API."""
    environment = {**os.environ, "EVALSCORE_API_URL": API_URL, "EVALSCORE_TOKEN": "local-demo"}
    override = {"source": "LOCAL", "promptId": prompt_id, "version": 1}
    process = subprocess.run(
        [
            "evalscore",
            "gate",
            "--evaluation",
            evaluation_id,
            "--prompt-ref",
            json.dumps(override),
            "--wait",
            "--timeout",
            str(TIMEOUT_SECONDS),
        ],
        env=environment,
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS + 30,
        check=False,
    )
    if process.returncode not in {0, 1}:
        sys.exit(f"CLI execution failed ({process.returncode}): {process.stderr} {process.stdout}")
    verdict = json.loads(process.stdout)
    if verdict.get("verdict") not in {"PASS", "FAIL"}:
        sys.exit("CLI did not return a gate verdict")
    expected_code = 0 if verdict["verdict"] == "PASS" else 1
    if process.returncode != expected_code:
        sys.exit("CLI exit code did not match the gate verdict")
    if call("GET", f"/v1/evaluation-runs/{verdict['runId']}/gate") != verdict:
        sys.exit("CLI gate differs from the REST gate")
    run = call("GET", f"/v1/evaluation-runs/{verdict['runId']}")
    if run["status"] != "COMPLETED" or run["summary"]["errored"]:
        sys.exit("CLI run did not complete without execution errors")
    if run["promptSnapshot"]["version"] != 1:
        sys.exit("CLI prompt override was not pinned in its run")
    evaluation = call("GET", f"/v1/evaluations/{evaluation_id}")
    if evaluation["target"]["prompt"]["version"] != 2:
        sys.exit("CLI prompt override changed the shared evaluation")
    print(
        f"phase 7 verified: CLI gate {verdict['verdict']} (exit {process.returncode}), "
        f"run {run['id']} pinned prompt v1; evaluation kept v2",
        flush=True,
    )


def main() -> None:
    prompt = call(
        "POST",
        "/v1/prompts",
        {
            "name": f"demo-support-{int(time.time())}",
            "description": "Prompt registry coverage for the local demo.",
            "messages": [
                {
                    "role": "system",
                    "content": "You are a concise support agent helping {{customerName}}.",
                }
            ],
            "origin": "MANUAL",
            "notes": "Created by seed_demo.py",
        },
    )
    prompt_id = prompt["id"]
    version = call(
        "POST",
        f"/v1/prompts/{prompt_id}/versions",
        {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a concise and accurate support agent helping {{customerName}}."
                    ),
                }
            ],
            "origin": "MANUAL",
            "notes": "Second immutable demo version",
        },
    )
    listed_versions = call("GET", f"/v1/prompts/{prompt_id}/versions")
    if len(listed_versions.get("data", [])) != 2 or version.get("version") != 2:
        sys.exit("prompt registry did not preserve both immutable versions")
    stored_prompt = call("GET", f"/v1/prompts/{prompt_id}")
    if stored_prompt.get("latestVersion") != 2:
        sys.exit("prompt metadata did not expose its latest version")
    print(f"prompt {prompt_id} created with immutable versions 1 and 2", flush=True)

    evaluation = call(
        "POST",
        "/v1/evaluations",
        {
            "name": "Demo · customer support",
            "description": "Local demo: LiteLLM proxy target judged by an Ollama model.",
            "target": {
                "kind": "LITELLM",
                "profile": "local-gateway",
                "model": "local-model",
                "prompt": {"source": "LOCAL", "promptId": prompt_id, "version": 2},
            },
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
            "repetitions": 2,
            "concurrency": 1,
        },
    )
    print(f"evaluation {evaluation['id']}", flush=True)
    for case in CASES:
        call("POST", f"/v1/evaluations/{evaluation['id']}/cases", {"kind": "SINGLE_TURN", **case})
    run = call("POST", f"/v1/evaluations/{evaluation['id']}/runs")
    print(f"run {run['id']} scheduled; waiting for the local models…", flush=True)
    run = wait_for_run(run)
    if run.get("promptSnapshot", {}).get("version") != 2:
        sys.exit("run did not pin the requested prompt version")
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

    verify_reliability(evaluation["id"], run)

    baseline = call(
        "PUT",
        f"/v1/evaluations/{evaluation['id']}/baseline",
        {"runId": run["id"]},
    )
    if baseline.get("runId") != run["id"]:
        sys.exit("baseline endpoint returned a different run")
    policy = call(
        "PUT",
        f"/v1/evaluations/{evaluation['id']}/gate-policy",
        {
            "minPassRate": 0.0,
            "maxScoreDrop": 1.0,
            "requiredMetrics": ["answer-relevancy"],
            "errorPolicy": "FAIL",
        },
    )
    if policy.get("requiredMetrics") != ["answer-relevancy"]:
        sys.exit("gate policy was not persisted")
    if call("GET", f"/v1/evaluations/{evaluation['id']}/baseline").get("runId") != run["id"]:
        sys.exit("baseline GET did not return the configured run")
    if call("GET", f"/v1/evaluations/{evaluation['id']}/gate-policy").get("requiredMetrics") != [
        "answer-relevancy"
    ]:
        sys.exit("gate policy GET did not return the configured metric")
    comparison = call("GET", f"/v1/evaluation-runs/{run['id']}/comparison")
    gate = call("GET", f"/v1/evaluation-runs/{run['id']}/gate")
    if comparison.get("baselineRunId") != run["id"] or gate.get("verdict") not in {
        "PASS",
        "FAIL",
    }:
        sys.exit("comparison or gate response was incomplete")
    print(f"baseline, comparison and gate verified: verdict={gate['verdict']}", flush=True)

    experiment = call(
        "POST",
        "/v1/experiments",
        {
            "name": "Demo · prompt experiment",
            "description": "Two target variants using the same captured evaluation dataset.",
            "evaluationId": evaluation["id"],
            "variants": [
                {
                    "name": "baseline",
                    "target": {
                        "kind": "LITELLM",
                        "profile": "local-gateway",
                        "model": "local-model",
                        "prompt": {"source": "LOCAL", "promptId": prompt_id, "version": 2},
                    },
                },
                {
                    "name": "candidate",
                    "target": {
                        "kind": "LITELLM",
                        "profile": "local-gateway",
                        "model": "local-model",
                        "prompt": {"source": "LOCAL", "promptId": prompt_id, "version": 2},
                    },
                },
            ],
            "baselineVariant": "baseline",
            "repetitions": 1,
        },
    )
    experiment = wait_for_experiment(experiment)
    leaderboard = call("GET", f"/v1/experiments/{experiment['id']}/leaderboard")
    if len(leaderboard.get("entries", [])) < 2:
        sys.exit("experiment leaderboard did not return both variants")
    print(f"experiment {experiment['id']} completed with leaderboard", flush=True)
    verify_cli(evaluation["id"], prompt_id)
    print(
        f"API docs: {API_DOCS_URL}  ·  results: GET /v1/evaluation-runs/{run['id']}/results",
        flush=True,
    )
    if run["status"] != "COMPLETED" or has_errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
