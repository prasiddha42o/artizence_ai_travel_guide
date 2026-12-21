# AI Travel Guide - Backend

Backend for an app where a user photographs a tourist attraction and gets back its name, history,
architecture, significance, visitor info, 4-5 facts and map coordinates, then chats about the place.
A Django + DRF API is the only public service. It calls an internal FastAPI service that runs a
vision-language model (Qwen2.5-VL through vLLM) and verifies the guess against Google Places.
Generated place content is cached per Google `place_id`, so a place is only generated once.
The full design is in [`docs/`](docs/AI_Travel_Guide_System_Design.pdf).

## Layout

```
django_api/   public API: accounts (OTP auth, profile), places (identify, history), chat, billing, core
ai_service/   internal AI service: /ai/identify, /ai/place-details, /ai/chat, /health
postman/      collection, local environment and two test photos
docs/         system design
```

Compose runs `postgres`, `redis`, `ai_service` (internal network only) and `django_api` (port 8000).

## Run it

Requires Docker.

```bash
cp .env.example .env
make up            # builds, runs migrations (plans are seeded by a migration), starts everything
make postman       # runs the Postman collection with newman (needs Node.js)
make test          # Django and ai_service test suites
```

The default `.env` runs in mock mode, which needs no GPU, Google key or Stripe account:

- `AI_MODE=mock`: any photo is identified as Swayambhunath, Kathmandu. A very dark photo gets low
  confidence, so it returns three candidates to confirm.
- Email uses the console backend. The OTP is printed in `make logs`, and while `DJANGO_DEBUG=1` it is
  also returned as `debug_code` by `/auth/otp/request`.
- `PAYMENTS_MODE=mock`: checkout returns a fake URL. The webhook accepts Stripe-shaped events signed
  with `X-Mock-Signature: HMAC-SHA256(raw body, PAYMENTS_WEBHOOK_SECRET)`.

Other commands: `make logs`, `make down`, `make migrate`, `make seed` (re-applies default plans),
`docker compose exec django_api python manage.py createsuperuser` for Django admin at `/admin/`.

## Live mode

1. Serve the model on a GPU machine:
   `vllm serve Qwen/Qwen2.5-VL-3B-Instruct --port 8000` (use the 7B model if accuracy needs it).
2. In `.env` set:
   ```
   AI_MODE=live
   VLM_BASE_URL=http://<gpu-host>:8000/v1      # host.docker.internal if vLLM runs on this machine
   VLM_MODEL=Qwen/Qwen2.5-VL-3B-Instruct
   GOOGLE_PLACES_API_KEY=<key with Places API (New) enabled>
   ```
3. For Stripe test mode set `PAYMENTS_MODE=stripe`, `STRIPE_SECRET_KEY=sk_test_...`, and forward
   webhooks with `stripe listen --forward-to localhost:8000/api/v1/payments/webhook`, copying the
   printed `whsec_...` into `STRIPE_WEBHOOK_SECRET`.
4. `make up` again. `make logs` shows `ai_service starting in live mode`.

For real email set `EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` and the `EMAIL_*` values.

## API

All routes are under `/api/v1` and need `Authorization: Bearer <access>` except auth, plans and the webhook.
Errors always look like `{"error": {"code": "...", "message": "..."}}`.

| Method | Path | Purpose |
|---|---|---|
| POST | `/auth/otp/request` | `{email, purpose: signup\|login}`. Sends a 6 digit code. 1 per minute, 5 per hour |
| POST | `/auth/otp/verify` | `{email, purpose, code}`. Creates the user on signup, returns access + refresh |
| POST | `/auth/token/refresh` | `{refresh}` returns a new access token |
| GET, PATCH | `/me` | Profile and settings |
| POST | `/identify` | Multipart `image` (jpg/png/webp, up to 10 MB). Returns place details or candidates |
| POST | `/identify/{id}/confirm` | `{google_place_id}` chosen from the candidates |
| GET | `/places/{id}` | Full place details |
| GET | `/history` | Your past identifications, paginated |
| GET, POST | `/chat/sessions` | List sessions, or start one with `{place_id}` |
| GET, POST | `/chat/sessions/{id}/messages` | Read messages, or send `{content}` |
| GET | `/plans` | Available plans |
| POST | `/subscriptions/checkout` | `{plan_id}` returns a checkout URL |
| GET | `/subscriptions/me` | Current plan and today's usage |
| POST | `/payments/webhook` | Gateway callback, signature checked, idempotent on `provider_ref` |

Status codes worth knowing: `429` for daily scan/chat limits and OTP rate limits, `503` when the AI
service is down or takes longer than 30 seconds, `404` for another user's identification or chat.

## Notes

- Identify flow: Django checks the daily quota, sends the image to ai_service, which resizes it,
  reads EXIF GPS, asks the VLM for `{name, city, country, confidence}` (retrying once on invalid JSON)
  and searches Google Places. Confidence of 0.6 or more with a match is `matched`, otherwise the top
  three candidates are returned. Django then creates the place and requests its content only if the
  place has none yet.
- ai_service is stateless and never touches the database. Prompts are in `ai_service/app/prompts.py`.
- Free plan: 5 scans and 20 chat messages per day. Pro: 100 scans and 500 messages.
- Stripe Checkout is used in one-time payment mode: each payment activates the plan for one period
  (30 days for monthly). There is no automatic renewal.
- Django tests use SQLite and an in-memory cache, and fake the ai_service at the HTTP layer.
  ai_service tests use the mock clients and a fake OpenAI-compatible server.
