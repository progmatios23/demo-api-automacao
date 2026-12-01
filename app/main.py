"""Webhook de automação: recebe evento, valida assinatura e enfileira.

Demonstra o padrão que uso em integrações: assinatura verificada antes de
interpretar o JSON, idempotência por `event_id` e resposta rápida (o
processamento pesado fica fora do request).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from collections import OrderedDict
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel, Field

SEGREDO = os.getenv("WEBHOOK_SECRET")
if not SEGREDO:
    raise RuntimeError("WEBHOOK_SECRET é obrigatório; sem ele o serviço não sobe.")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN")
JANELA_SEGUNDOS = int(os.getenv("WEBHOOK_JANELA", "300"))
MAX_EVENTOS = 500

app = FastAPI(title="Webhook de automação", version="1.0.0")
eventos: "OrderedDict[str, dict[str, Any]]" = OrderedDict()


class Evento(BaseModel):
    event_id: str = Field(min_length=1, max_length=80)
    tipo: str = Field(min_length=1, max_length=40)
    payload: dict[str, Any] = Field(default_factory=dict)


def assinatura_valida(corpo: bytes, timestamp: str | None, assinatura: str | None) -> bool:
    if not timestamp or not assinatura:
        return False
    try:
        quando = int(timestamp)
    except ValueError:
        return False
    if abs(time.time() - quando) > JANELA_SEGUNDOS:
        return False
    esperado = hmac.new(SEGREDO.encode(), f"{timestamp}.".encode() + corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, assinatura)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "eventos": len(eventos), "janela_s": JANELA_SEGUNDOS}


@app.post("/webhook", status_code=202)
async def webhook(
    request: Request,
    x_timestamp: str | None = Header(default=None),
    x_signature: str | None = Header(default=None),
) -> dict:
    corpo = await request.body()
    if not assinatura_valida(corpo, x_timestamp, x_signature):
        raise HTTPException(status_code=401, detail="assinatura inválida ou expirada")
    try:
        evento = Evento.model_validate_json(corpo)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"payload inválido: {exc}") from None
    if evento.event_id in eventos:
        return {"status": "duplicado", "event_id": evento.event_id}
    eventos[evento.event_id] = {
        "tipo": evento.tipo,
        "payload": evento.payload,
        "recebido_em": int(time.time()),
    }
    while len(eventos) > MAX_EVENTOS:
        eventos.popitem(last=False)
    return {"status": "aceito", "event_id": evento.event_id}


@app.get("/eventos")
def listar(x_admin_token: str | None = Header(default=None), limite: int = 20,
           tipo: str | None = None) -> dict:
    if not ADMIN_TOKEN or not hmac.compare_digest(x_admin_token or "", ADMIN_TOKEN):
        raise HTTPException(status_code=403, detail="token de administração inválido")
    limite = max(1, min(limite, 100))
    itens = [
        {"event_id": chave, **valor}
        for chave, valor in eventos.items()
        if not tipo or valor["tipo"] == tipo
    ][-limite:]
    return {"total": len(itens), "itens": itens}
