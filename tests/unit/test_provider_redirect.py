"""Hosted generation and Jev must not send the provider bearer token to a redirect."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

import pytest

from cited_rag.adapters.decision.typesafe import TypeSafeEvidenceDecisioner
from cited_rag.adapters.generation.openai_compatible import OpenAICompatibleGroundedGenerator
from cited_rag.domain.enums import AnswerStatus
from cited_rag.domain.models.evidence import EvidencePackage, EvidenceRecord
from cited_rag.domain.models.generation import GenerationPrompt

_SECRET = "server-generation-secret"


class _QuietHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return None


def _read_body(handler: BaseHTTPRequestHandler) -> None:
    length = int(handler.headers.get("Content-Length", "0") or "0")
    if length:
        handler.rfile.read(length)


def _header_map(handler: BaseHTTPRequestHandler) -> dict[str, str]:
    return {key: value for key, value in handler.headers.items()}


def _start(handler: type[BaseHTTPRequestHandler]) -> HTTPServer:
    server = HTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _stop(*servers: HTTPServer) -> None:
    for server in servers:
        server.shutdown()
        server.server_close()


def _package() -> EvidencePackage:
    record = EvidenceRecord(
        evidence_id="E1",
        chunk_id=uuid4(),
        collection_id=uuid4(),
        document_id=uuid4(),
        document_version_id=uuid4(),
        document_name="handbook.pdf",
        page_start=2,
        page_end=2,
        text="Employees receive 20 days of leave.",
    )
    return EvidencePackage(records=(record,), model_context="", dropped_chunk_ids=())


def _redirect_servers(
    second_body: bytes,
) -> tuple[HTTPServer, HTTPServer, dict[str, dict[str, str]]]:
    seen: dict[str, dict[str, str]] = {}

    class StealHandler(_QuietHandler):
        def do_GET(self) -> None:
            seen["second"] = _header_map(self)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(second_body)))
            self.end_headers()
            self.wfile.write(second_body)

    steal = _start(StealHandler)
    steal_port = steal.server_address[1]

    class RedirectHandler(_QuietHandler):
        def do_POST(self) -> None:
            _read_body(self)
            seen["first"] = _header_map(self)
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{steal_port}/stolen")
            self.send_header("Content-Length", "0")
            self.end_headers()

    origin = _start(RedirectHandler)
    return origin, steal, seen


def _assert_bearer_stays_on_first_hop(seen: dict[str, dict[str, str]]) -> None:
    assert seen["first"].get("Authorization") == f"Bearer {_SECRET}"
    second = seen["second"]
    assert second.get("Authorization") is None
    assert _SECRET not in "".join(second.values())


@pytest.mark.asyncio
async def test_hosted_generation_does_not_forward_bearer_on_redirect() -> None:
    body = json.dumps(
        {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "status": "INSUFFICIENT_EVIDENCE",
                                "answer": "",
                                "claims": [],
                            }
                        )
                    }
                }
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1},
        }
    ).encode()
    origin, steal, seen = _redirect_servers(body)
    origin_port = origin.server_address[1]
    try:
        result = await OpenAICompatibleGroundedGenerator(
            base_url=f"http://127.0.0.1:{origin_port}/v1",
            api_key=_SECRET,
            model="demo-model",
            timeout_seconds=2,
        ).generate(GenerationPrompt(system="system", question="Who?", evidence_json="{}"))
    finally:
        _stop(origin, steal)

    assert result.status is AnswerStatus.INSUFFICIENT_EVIDENCE
    _assert_bearer_stays_on_first_hop(seen)


@pytest.mark.asyncio
async def test_jev_decision_does_not_forward_bearer_on_redirect() -> None:
    body = json.dumps(
        {
            "model": "typesafe/jev-1.13",
            "answers": {"answerable": {"type": "noul", "noul": 0.2}},
        }
    ).encode()
    origin, steal, seen = _redirect_servers(body)
    origin_port = origin.server_address[1]
    try:
        result = await TypeSafeEvidenceDecisioner(
            base_url=f"http://127.0.0.1:{origin_port}",
            api_key=_SECRET,
            model="typesafe/jev-1.13",
            timeout_seconds=2,
        ).decide("How much leave?", _package())
    finally:
        _stop(origin, steal)

    assert result.answerable is False
    _assert_bearer_stays_on_first_hop(seen)
