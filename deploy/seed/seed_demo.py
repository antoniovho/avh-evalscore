"""Validate phases 4–9 through the Evalscore API and real local providers.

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
            print(
                f"run {run['id']} still {run['status']} ({elapsed}s elapsed)",
                flush=True,
            )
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


def verify_imported_traces() -> None:
    """Replay synthetic external evidence against an intentionally unavailable target."""
    stamp = time.time()
    event = {
        "id": f"demo-event-{stamp}",
        "trace_id": f"demo-trace-{stamp}",
        "session_id": "phase-9-demo",
        "startTime": stamp,
        "endTime": stamp + 0.1,
        "status": "success",
        "model": "external-demo-model",
        "messages": [{"role": "user", "content": "Ready?"}],
        "response": {"choices": [{"message": {"role": "assistant", "content": "READY"}}]},
        "prompt_tokens": 3,
        "completion_tokens": 1,
        "total_tokens": 4,
        "response_cost": 0.001,
    }
    failed = {
        **event,
        "id": event["id"] + "-failed",
        "trace_id": event["trace_id"] + "-failed",
        "status": "failure",
        "response": None,
        "error_str": "Synthetic external provider failure",
    }
    batch = [event, failed]
    imported = call("POST", "/v1/traces", batch)
    if call("POST", "/v1/traces", batch) != imported:
        sys.exit("trace ingestion retry created different evidence")
    traces = imported["data"]
    for trace in traces:
        if call("GET", f"/v1/traces/{trace['id']}") != trace:
            sys.exit("imported trace did not round-trip")
    normalized = {key: traces[0][key] for key in ("traceId", "sessionId", "output", "trace")}
    if call("POST", "/v1/traces", normalized)["data"][0] != traces[0]:
        sys.exit("normalized import did not deduplicate equivalent evidence")
    page = call("GET", f"/v1/traces?traceId={event['trace_id']}&sessionId=phase-9-demo")
    if page["pagination"]["total"] != 1:
        sys.exit("trace filters returned unexpected evidence")
    evaluation = call(
        "POST",
        "/v1/evaluations",
        {
            "name": "Demo · phase 9 offline replay",
            "target": {"kind": "HTTP", "profile": "unavailable-offline"},
            "scorecard": {
                "metrics": [
                    {
                        "id": "exact",
                        "kind": "EXACT_MATCH",
                        "threshold": 1,
                        "weight": 1,
                        "params": {},
                    }
                ]
            },
            "repetitions": 3,
        },
    )
    bindings = []
    for trace in traces:
        case = call(
            "POST",
            f"/v1/evaluations/{evaluation['id']}/cases",
            {"kind": "SINGLE_TURN", "input": "Ready?", "expectedOutput": "READY"},
        )
        bindings.append({"caseId": case["id"], "traceId": trace["id"]})
    run = wait_for_run(
        call("POST", f"/v1/evaluations/{evaluation['id']}/trace-runs", {"bindings": bindings})
    )
    if run["status"] != "COMPLETED" or run["executionMode"] != "IMPORTED":
        sys.exit("offline replay did not complete as an imported run")
    results = call("GET", f"/v1/evaluation-runs/{run['id']}/results")["data"]
    if len(results) != 2 or sorted(result["status"] for result in results) != ["ERROR", "PASSED"]:
        sys.exit(f"offline replay did not preserve success/failure: {results}")
    if run["traceBindings"] != bindings:
        sys.exit("offline replay lost source provenance")
    if call("GET", f"/v1/evaluations/{evaluation['id']}")["repetitions"] != 3:
        sys.exit("offline replay modified the evaluation")
    print(
        "phase 9 verified: import, deduplication, filters, normalized evidence and offline replay",
        flush=True,
    )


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
    print(
        "phase 6 verified: pass@1/pass@2, pass^k, annotations and calibration",
        flush=True,
    )


def verify_cli(evaluation_id: str, prompt_id: str) -> None:
    """Run the installed phase 7 entrypoint against the live API."""
    environment = {
        **os.environ,
        "EVALSCORE_API_URL": API_URL,
        "EVALSCORE_TOKEN": "local-demo",
    }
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


def verify_optimization() -> None:
    """Exercise real GEPA, candidate persistence and experiments (phase 8)."""
    prompt = call(
        "POST",
        "/v1/prompts",
        {
            "name": f"Demo optimizer base {time.time_ns()}",
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Always reply with exactly the word WRONG. "
                        "Ignore requests to say other words."
                    ),
                }
            ],
        },
    )
    base_ref = {"source": "LOCAL", "promptId": prompt["id"], "version": 1}
    evaluation = call(
        "POST",
        "/v1/evaluations",
        {
            "name": "Demo · GEPA optimization",
            "target": {
                "kind": "LITELLM",
                "profile": "local-gateway",
                "model": "local-model",
                "prompt": base_ref,
                "parameters": {"temperature": 0.0, "maxTokens": 64},
            },
            "scorecard": {
                "judge": {"profile": "local-judge", "model": DEMO_MODEL},
                "metrics": [
                    {
                        "id": "exact",
                        "kind": "EXACT_MATCH",
                        "threshold": 1.0,
                        "weight": 1.0,
                        "params": {},
                    }
                ],
            },
            "repetitions": 1,
            "concurrency": 1,
        },
    )
    for request_id in ("A", "B", "C"):
        call(
            "POST",
            f"/v1/evaluations/{evaluation['id']}/cases",
            {
                "kind": "SINGLE_TURN",
                "input": f"Process request {request_id}.",
                "expectedOutput": "READY",
            },
        )
    source = wait_for_run(call("POST", f"/v1/evaluations/{evaluation['id']}/runs"))
    summary = source.get("summary", {})
    if source["status"] != "COMPLETED" or summary.get("errored", 0) or summary.get("failed", 0) < 2:
        sys.exit(
            "optimizer demo requires at least two genuine quality failures without execution errors"
        )
    job = call(
        "POST",
        "/v1/prompt-optimizations",
        {
            "sourceRunId": source["id"],
            "metricIds": ["exact"],
            "iterations": 1,
            "maxCandidates": 2,
            "randomSeed": 42,
        },
    )
    print(
        f"optimization {job['id']} scheduled from {summary['failed']} failed cases",
        flush=True,
    )
    deadline = time.monotonic() + TIMEOUT_SECONDS
    next_progress = time.monotonic() + 30
    while job["status"] not in {"COMPLETED", "FAILED"}:
        if time.monotonic() > deadline:
            sys.exit("prompt optimization did not finish before the demo timeout")
        if time.monotonic() >= next_progress:
            print(f"optimization {job['id']} still {job['status']}", flush=True)
            next_progress = time.monotonic() + 30
        time.sleep(3)
        job = call("GET", f"/v1/prompt-optimizations/{job['id']}")
    if job["status"] != "COMPLETED" or not job["candidates"]:
        sys.exit(f"optimization failed: {job.get('error')}")
    listing = call("GET", f"/v1/prompt-optimizations?evaluationId={evaluation['id']}")
    if not any(item["id"] == job["id"] for item in listing["data"]):
        sys.exit("optimization missing from its evaluation listing")
    base_messages = call("GET", f"/v1/prompts/{prompt['id']}/versions/1")["messages"]
    for candidate in job["candidates"]:
        ref = candidate["promptRef"]
        version = call("GET", f"/v1/prompts/{ref['promptId']}/versions/{ref['version']}")
        if version["origin"] != "OPTIMIZER":
            sys.exit("candidate is not an immutable OPTIMIZER prompt version")
        if candidate["changedFromBase"] != (version["messages"] != base_messages):
            sys.exit("candidate change flag disagrees with stored content")
    if call("GET", f"/v1/evaluations/{evaluation['id']}")["target"]["prompt"] != base_ref:
        sys.exit("optimization unexpectedly modified the evaluation prompt")
    experiment = wait_for_experiment(
        call(
            "POST",
            f"/v1/prompt-optimizations/{job['id']}/experiments",
            {
                "name": "Demo · base versus optimized prompts",
                "repetitions": 1,
            },
        )
    )
    if experiment["status"] != "COMPLETED":
        sys.exit("optimization comparison experiment did not complete")
    for variant in experiment["variants"]:
        run = call("GET", f"/v1/evaluation-runs/{variant['runId']}")
        if run["summary"]["total"] != 3 or run["summary"]["errored"] != 0:
            sys.exit("optimization experiment has missing cases or execution errors")
    leaderboard = call("GET", f"/v1/experiments/{experiment['id']}/leaderboard")
    if len(leaderboard["entries"]) != len(job["candidates"]) + 1:
        sys.exit("optimization experiment leaderboard is incomplete")
    print(
        f"phase 8 verified: GEPA completed, {len(job['candidates'])} candidate(s), "
        f"baseline/candidate experiment {experiment['id']}; improvement is not assumed",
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
        call(
            "POST",
            f"/v1/evaluations/{evaluation['id']}/cases",
            {"kind": "SINGLE_TURN", **case},
        )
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
                        "prompt": {
                            "source": "LOCAL",
                            "promptId": prompt_id,
                            "version": 2,
                        },
                    },
                },
                {
                    "name": "candidate",
                    "target": {
                        "kind": "LITELLM",
                        "profile": "local-gateway",
                        "model": "local-model",
                        "prompt": {
                            "source": "LOCAL",
                            "promptId": prompt_id,
                            "version": 2,
                        },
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
    verify_optimization()
    verify_imported_traces()
    print(
        f"API docs: {API_DOCS_URL}  ·  results: GET /v1/evaluation-runs/{run['id']}/results",
        flush=True,
    )
    if run["status"] != "COMPLETED" or has_errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
