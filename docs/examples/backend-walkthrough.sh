#!/usr/bin/env bash
# Creates synthetic guide resources in the local API; never calls a model.
set -euo pipefail
API_URL="${API_URL:-http://127.0.0.1:8080}"
TOKEN="${TOKEN:-local-development}"
case "$API_URL" in
  http://localhost:*|http://127.0.0.1:*) ;;
  *) printf 'Use a local API origin for this write-enabled walkthrough.\n' >&2; exit 1 ;;
esac
if [[ "${EVALSCORE_GUIDE_WRITE:-}" != 1 ]]; then
  printf 'Set EVALSCORE_GUIDE_WRITE=1 to create synthetic guide data.\n' >&2
  exit 1
fi
command -v jq >/dev/null
api() {
  local method="$1" route="$2"
  shift 2
  curl --fail-with-body -sS -X "$method" "$API_URL$route" \
    -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' "$@"
}
wait_run() {
  local id="$1" state payload
  for ((attempt=0; attempt<60; attempt++)); do
    payload=$(api GET "/v1/evaluation-runs/$id")
    state=$(jq -r '.status' <<<"$payload")
    case "$state" in
      COMPLETED) printf '%s\n' "$payload"; return ;;
      FAILED|CANCELLED) printf '%s\n' "$payload" >&2; return 1 ;;
    esac
    sleep 2
  done
  printf 'Run did not finish in 120 seconds: %s\n' "$id" >&2
  return 1
}
suite=$(api POST /v1/evaluations --data-binary '{
  "name":"Guía offline: saludo",
  "target":{"kind":"HTTP","profile":"unavailable-offline"},
  "scorecard":{"metrics":[{"id":"exact","kind":"EXACT_MATCH","threshold":1,"weight":1,"params":{}}]},
  "repetitions":3,"concurrency":1
}')
evaluation_id=$(jq -er '.id' <<<"$suite")
case_data=$(api POST "/v1/evaluations/$evaluation_id/cases" --data-binary '{
  "kind":"SINGLE_TURN","input":"Reply READY.","expectedOutput":"READY"
}')
case_id=$(jq -er '.id' <<<"$case_data")
# Success and quality regression; neither is an external execution error.
for value in READY WRONG; do
  trace=$(api POST /v1/traces --data-binary "$(jq -nc --arg value "$value" --arg suite "$evaluation_id" '{
    traceId:($suite+"-"+$value),sessionId:$suite,output:$value,
    trace:{steps:[{kind:"MODEL",name:"synthetic-guide",input:"Reply READY.",output:$value,
      status:"OK",startedAt:"2026-12-31T10:00:00Z",finishedAt:"2026-12-31T10:00:01Z"}]}
  }')")
  trace_id=$(jq -er '.data[0].id' <<<"$trace")
  queued=$(api POST "/v1/evaluations/$evaluation_id/trace-runs" --data-binary "$(
    jq -nc --arg case "$case_id" --arg trace "$trace_id" '{bindings:[{caseId:$case,traceId:$trace}]}'
  )")
  run_id=$(jq -er '.id' <<<"$queued")
  completed=$(wait_run "$run_id")
  jq -e '.executionMode=="IMPORTED" and .snapshot.repetitions==1 and .summary.total==1 and .summary.errored==0' <<<"$completed" >/dev/null
  if [[ "$value" == READY ]]; then
    baseline_id="$run_id"
    jq -e '.summary.passed==1 and .results[0].score==1' <<<"$completed" >/dev/null
  else
    candidate_id="$run_id"
    jq -e '.summary.failed==1 and .results[0].score==0' <<<"$completed" >/dev/null
    result_id=$(jq -er '.results[0].id' <<<"$completed")
  fi
done
api PUT "/v1/evaluations/$evaluation_id/baseline" \
  --data-binary "$(jq -nc --arg run "$baseline_id" '{runId:$run}')" >/dev/null
api PUT "/v1/evaluations/$evaluation_id/gate-policy" \
  --data-binary '{"minPassRate":1,"maxScoreDrop":0,"requiredMetrics":["exact"],"errorPolicy":"FAIL"}' >/dev/null
comparison=$(api GET "/v1/evaluation-runs/$candidate_id/comparison")
jq -e '.regressions==1 and .summary.scoreDelta == -1 and .gate.verdict=="FAIL"' <<<"$comparison" >/dev/null
annotation_path="/v1/evaluation-runs/$candidate_id/results/$result_id/annotations/exact"
annotation=$(api PUT "$annotation_path" --data-binary '{"passed":false,"score":0,"comment":"Anotación sintética para verificar la guía"}')
jq -e '.passed==false and .score==0' <<<"$annotation" >/dev/null
calibration=$(api GET "/v1/evaluation-runs/$candidate_id/calibration")
jq -e '.metrics[0].agreement==1 and .metrics[0].confusion.trueNegative==1' <<<"$calibration" >/dev/null
api DELETE "$annotation_path" >/dev/null
api GET "/v1/evaluations/$evaluation_id" | jq -e '.repetitions==3' >/dev/null
printf 'Verified: pass=1, candidate score=0, regression=-1, gate=FAIL, human agreement=1.\n'
printf 'Evaluation: %s\nBaseline: %s\nCandidate: %s\n' "$evaluation_id" "$baseline_id" "$candidate_id"
printf 'Synthetic data retained. Annotation deleted; baseline and policy retained for inspection.\n'
