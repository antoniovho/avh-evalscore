from fastapi import FastAPI
from fastapi.testclient import TestClient

from evalscore.infrastructure.adapters.input.http.security import (
    JwtAuthenticationMiddleware,
    MockJwtAuthenticator,
)


def test_ingestion_key_only_authorizes_post_traces_and_custom_header():
    app = FastAPI()
    app.add_middleware(
        JwtAuthenticationMiddleware,
        authenticator=MockJwtAuthenticator("user"),
        ingestion_api_key="ingest-secret",
        ingestion_header="X-Log-Key",
    )

    @app.api_route("/v1/traces", methods=["GET", "POST"])
    async def traces():
        return {"ok": True}

    @app.post("/v1/evaluations")
    async def evaluations():
        return {"ok": True}

    with TestClient(app) as client:
        key = {"X-Log-Key": "ingest-secret"}
        assert client.post("/v1/traces", headers=key).status_code == 200
        assert client.get("/v1/traces", headers=key).status_code == 401
        assert client.post("/v1/evaluations", headers=key).status_code == 401
        assert client.post("/v1/traces", headers={"X-Log-Key": "wrong"}).status_code == 401
        assert (
            client.post("/v1/traces", headers={"Authorization": "Bearer token"}).status_code == 200
        )
