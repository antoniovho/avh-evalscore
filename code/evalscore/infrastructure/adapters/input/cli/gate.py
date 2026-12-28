"""The evalscore command: schedule a run and optionally wait for the REST gate."""

import argparse
import json
import math
import os
import sys
from collections.abc import Sequence
from uuid import UUID

import httpx
from avh_evalscore_server.models.prompt_ref import PromptRef

from evalscore.infrastructure.adapters.input.cli.gate_client import (
    GateClient,
    GateClientError,
    GateWaitTimeout,
)


def _positive_number(value: str) -> float:
    try:
        number = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive finite number") from error
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be a positive finite number")
    return number


def _prompt_ref(value: str) -> dict:
    try:
        reference = PromptRef.model_validate(json.loads(value))
    except ValueError as error:
        raise argparse.ArgumentTypeError(
            "must be a PromptRef JSON object with source and promptId"
        ) from error
    return reference.model_dump(mode="json", by_alias=True, exclude_none=True)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evalscore")
    commands = parser.add_subparsers(dest="command", required=True)
    gate = commands.add_parser("gate", help="Schedule a run and check its configured quality gate")
    gate.add_argument("--evaluation", required=True, type=UUID)
    gate.add_argument(
        "--prompt-ref", type=_prompt_ref, help="PromptRef JSON, applied only to this run"
    )
    gate.add_argument(
        "--wait", action="store_true", help="Wait for completion and return the gate exit code"
    )
    gate.add_argument(
        "--timeout",
        type=_positive_number,
        default=600,
        help="Total time budget in seconds (default: 600)",
    )
    gate.add_argument(
        "--poll-interval",
        type=_positive_number,
        default=2,
        help="Polling interval in seconds (default: 2)",
    )
    gate.add_argument(
        "--api-url", default=os.environ.get("EVALSCORE_API_URL", "http://localhost:8080")
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Return 0 for PASS/scheduled, 1 for failed gate/run, 2 for errors, 3 for timeout."""
    parser = _parser()
    args = parser.parse_args(argv)
    token = os.environ.get("EVALSCORE_TOKEN")
    if not token:
        parser.error("EVALSCORE_TOKEN is required")
    try:
        url = httpx.URL(args.api_url)
        if (
            url.scheme not in {"http", "https"}
            or not url.host
            or url.userinfo
            or url.query
            or url.fragment
        ):
            parser.error("--api-url must be an HTTP(S) URL without credentials, query or fragment")
        with httpx.Client(
            base_url=url, headers={"Authorization": f"Bearer {token}"}, follow_redirects=False
        ) as client:
            outcome = GateClient(client).execute(
                args.evaluation,
                prompt_ref=args.prompt_ref,
                wait=args.wait,
                timeout=args.timeout,
                poll_interval=args.poll_interval,
            )
        print(json.dumps(outcome.payload))
        return outcome.exit_code
    except GateWaitTimeout as error:
        print(str(error), file=sys.stderr)
        return 3
    except (GateClientError, httpx.InvalidURL) as error:
        message = str(error) if isinstance(error, GateClientError) else "Invalid API URL"
        print(message, file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Interrupted; any accepted run continues on the server", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
