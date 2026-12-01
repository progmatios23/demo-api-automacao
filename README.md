# API + automação — webhook assinado

[![ci](https://github.com/progmatios23/demo-api-automacao/actions/workflows/ci.yml/badge.svg)](https://github.com/progmatios23/demo-api-automacao/actions/workflows/ci.yml)

Serviço mínimo que recebe evento de outro sistema com **HMAC-SHA256**, valida a janela de tempo,
confere a assinatura antes de interpretar o JSON, evita duplicidade por
`event_id` e devolve 202 sem segurar o request. É o padrão que uso quando o
cliente pergunta "como sei que veio de vocês?".

## Endpoints
| método | rota | o que faz |
| --- | --- | --- |
| GET | `/health` | status e quantidade de eventos |
| POST | `/webhook` | valida assinatura e aceita evento |
| GET | `/eventos` | lista eventos; exige `X-Admin-Token` (filtro `tipo`, `limite`) |

Assinatura: `HMAC_SHA256(secret, "<timestamp>." + corpo)` no header
`X-Signature`, com `X-Timestamp` em segundos (janela de 5 min).

## Rodar
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# docs: http://127.0.0.1:8000/docs
```

## Exemplo de chamada
```bash
TS=$(date +%s); BODY='{"event_id":"evt-1","tipo":"pedido.criado","payload":{"id":10}}'
SIG=$(printf '%s' "$TS.$BODY" | openssl dgst -sha256 -hmac "$WEBHOOK_SECRET" -hex | awk '{print $2}')
curl -s -X POST http://127.0.0.1:8000/webhook -H "Content-Type: application/json" \
  -H "X-Timestamp: $TS" -H "X-Signature: $SIG" -d "$BODY"
```

## Testes
```bash
pytest -q
```
6 testes cobrindo assinatura válida, assinatura errada, timestamp expirado,
idempotência, listagem por tipo e health.

## Deploy
`vercel.json` pronto para Vercel (runtime `@vercel/python`). Defina
`WEBHOOK_SECRET` e `ADMIN_TOKEN` no projeto — sem `WEBHOOK_SECRET` o serviço não
sobe, por decisão de segurança. Também roda em qualquer host com `uvicorn`.

## Produção
Para volume real, troque o `OrderedDict` por Redis/Postgres e processe a fila
fora do request. O contrato (assinatura, 202, idempotência) não muda.

MIT.
