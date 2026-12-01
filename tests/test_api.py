import hashlib
import hmac
import json
import os
import time

os.environ["WEBHOOK_SECRET"] = "segredo-de-teste"
os.environ["ADMIN_TOKEN"] = "admin-de-teste"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import SEGREDO, app  # noqa: E402

cliente = TestClient(app)


def assinar(corpo: bytes, quando: int | None = None) -> tuple[str, str]:
    quando = quando or int(time.time())
    macro = hmac.new(SEGREDO.encode(), f"{quando}.".encode() + corpo, hashlib.sha256).hexdigest()
    return str(quando), macro


def enviar(dados: dict, quando: int | None = None):
    corpo = json.dumps(dados).encode()
    ts, assinatura = assinar(corpo, quando)
    return cliente.post("/webhook", content=corpo, headers={
        "X-Timestamp": ts, "X-Signature": assinatura, "Content-Type": "application/json",
    })


def test_health():
    assert cliente.get("/health").json()["ok"] is True


def test_evento_valido():
    resposta = enviar({"event_id": "evt-1", "tipo": "pedido.criado", "payload": {"id": 10}})
    assert resposta.status_code == 202
    assert resposta.json()["status"] == "aceito"


def test_assinatura_errada():
    corpo = b'{"event_id":"evt-2","tipo":"x"}'
    resposta = cliente.post("/webhook", content=corpo, headers={
        "X-Timestamp": str(int(time.time())), "X-Signature": "0" * 64,
    })
    assert resposta.status_code == 401


def test_timestamp_expirado():
    corpo = b'{"event_id":"evt-3","tipo":"x"}'
    antigo = int(time.time()) - 3600
    ts, assinatura = assinar(corpo, antigo)
    resposta = cliente.post("/webhook", content=corpo, headers={
        "X-Timestamp": ts, "X-Signature": assinatura,
    })
    assert resposta.status_code == 401


def test_idempotencia():
    dados = {"event_id": "evt-4", "tipo": "nota.emitida", "payload": {}}
    assert enviar(dados).json()["status"] == "aceito"
    assert enviar(dados).json()["status"] == "duplicado"


def test_listar_sem_token_da_403():
    assert cliente.get("/eventos").status_code == 403


def test_listar_por_tipo():
    enviar({"event_id": "evt-5", "tipo": "a", "payload": {}})
    enviar({"event_id": "evt-6", "tipo": "b", "payload": {}})
    resposta = cliente.get("/eventos", params={"tipo": "b"},
                           headers={"X-Admin-Token": "admin-de-teste"}).json()
    assert resposta["total"] == 1
    assert resposta["itens"][0]["event_id"] == "evt-6"
