# Dynamic Payment Gateway Routing Service

## Repository Details

- GitHub: [notakwithac/transaction-gateway-assignment](https://github.com/notakwithac/transaction-gateway-assignment.git)
- Default branch: `main`
- Current history shape: `3` commits (iterative timeline)
- Primary folders: `src/`, `test/`
- Root files: `.gitignore`, `Dockerfile`, `README.md`, `docker-compose.yml`, `requirements.txt`

### Clone

```bash
git clone https://github.com/notakwithac/transaction-gateway-assignment.git
cd transaction-gateway-assignment
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.index:app --reload --port 3000
```

Service starts on `http://localhost:3000`.

## APIs

### Initiate Transaction

- Endpoint: `POST /transactions/initiate`
- Optional idempotency: `x-idempotency-key` header (same key + same payload replays original response, same key + different payload returns `409`)
- Example payload:

```json
{
  "order_id": "ORD123",
  "amount": 499.0,
  "payment_instrument": {
    "type": "card",
    "card_number": "****",
    "expiry": "12/29"
  }
}
```

### Callback

- Endpoint: `POST /transactions/callback`
- Signature: required via `x-callback-signature` header (HMAC SHA256 of payload using gateway secret), or gateway-native signature field (`hash`, `razorpay_signature`, `cf_signature`)
- Generic payload:

```json
{
  "order_id": "ORD123",
  "transaction_id": "txn_uuid",
  "gateway": "razorpay",
  "status": "success"
}
```

- Gateway-specific examples also supported:
  - PayU style (`txnid`, `hash`, `error_Message`)
  - Cashfree style (`cf_payment_id`, `payment_status`, `payment_message`)

## Assignment Checklist Mapping

- Weighted routing: gateways are selected via weighted random across healthy gateways only.
- Health-aware exclusion: callback outcomes update rolling success-rate stats, and gateways below threshold are marked unhealthy and excluded for cooldown period.
- Multiple attempts for same order: supported; callback resolution by `order_id` picks the latest pending transaction for the gateway.
- Mock gateways: adapter layer returns mock gateway acknowledgement/references, no real PSP calls.
- Extensible callback normalization: mapper strategy supports generic + gateway-specific callback payload shapes.
- Logging: structured JSON logs capture routing decisions, callback processing, health state changes, and failures.

## Gateway Health Rules

- Rolling health window: `HEALTH_WINDOW_MINUTES` (default 15)
- Threshold: `SUCCESS_THRESHOLD` (default 0.9; gateways are shut off if rolling success rate drops below 90%)
- Minimum samples: `MIN_SAMPLE_SIZE` (default 20)
- Unhealthy cooldown: `UNHEALTHY_DURATION_MINUTES` (default 30)
- Active probing: background health checks run every `GATEWAY_HEALTH_CHECK_INTERVAL_SECONDS` (default 30) when `ENABLE_GATEWAY_HEALTH_CHECKS=true`
- Probe simulation (mock gateways): set `GATEWAY_HEALTH_CHECK_SUCCESS_RATES` (JSON) to control probe pass-rate per gateway, e.g. `{"razorpay":0.8,"payu":1.0,"cashfree":0.6}`
- Payment call simulation (mock gateways): set `GATEWAY_PAYMENT_SUCCESS_RATES` (JSON) to control initiation pass-rate per gateway, e.g. `{"razorpay":0.0,"payu":1.0,"cashfree":1.0}`

## Testing

```bash
pytest
```

Current automated coverage includes:
- weighted routing behavior and healthy/unhealthy filtering
- health degradation and auto-recovery after cooldown
- callback payload normalization (generic + Cashfree)
- end-to-end initiate/callback flows, callback idempotency
- callback by `order_id` for multiple attempts
- PayU callback payload shape handling

## Docker

```bash
docker compose up --build
```

## Environment variables

- `PORT`
- `GATEWAY_WEIGHTS` (JSON string)
- `SUCCESS_THRESHOLD`
- `HEALTH_WINDOW_MINUTES`
- `UNHEALTHY_DURATION_MINUTES`
- `MIN_SAMPLE_SIZE`
- `RAZORPAY_CALLBACK_SECRET`
- `PAYU_CALLBACK_SECRET`
- `CASHFREE_CALLBACK_SECRET`
- `ENABLE_GATEWAY_HEALTH_CHECKS`
- `GATEWAY_HEALTH_CHECK_INTERVAL_SECONDS`
- `GATEWAY_HEALTH_CHECK_SUCCESS_RATES` (JSON map of gateway -> success probability between `0` and `1`)
- `GATEWAY_PAYMENT_SUCCESS_RATES` (JSON map of gateway -> payment initiation success probability between `0` and `1`)
