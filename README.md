# API + automação — webhook assinado

Serviço mínimo que recebe evento de outro sistema com **HMAC-SHA256**, valida
janela de tempo, evita duplicidade por `event_id` e devolve 202 sem segurar o
request. É o padrão que uso quando o cliente pergunta "como sei que veio de
vocês?".

## Endpoints
| método | rota | o que faz |
| --- | --- | --- |
| GET | `/health` | status e quantidade de eventos |
| POST | `/webhook` | valida assinatura e aceita evento |
| GET | `/eventos` | lista eventos (filtro `tipo`, `limite`) |

Assinatura: `HMAC_SHA256(secret, "<timestamp>." + corpo)` no header
`X-Signature`, com `X-Timestamp` em segundos (janela de 5 min).

## Rodar
```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
# docs: http://127.0.0.1:8000/docs
```

## Testes
```bash
pytest -q
```
6 testes cobrindo assinatura válida, assinatura errada, timestamp expirado,
idempotência, listagem por tipo e health.

## Deploy
`vercel.json` pronto para Vercel (runtime `@vercel/python`). Defina
`WEBHOOK_SECRET` no projeto. Também roda em qualquer host com `uvicorn`.

## Produção
Para volume real, troque o `OrderedDict` por Redis/Postgres e processe a fila
fora do request. O contrato (assinatura, 202, idempotência) não muda.

MIT.
