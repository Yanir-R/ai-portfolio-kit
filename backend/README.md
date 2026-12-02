# AI Portfolio Backend

FastAPI service on Google Cloud Run. Answers chat questions grounded in local markdown via the Gemini API, serves project data, and forwards contact emails.

## Project structure

```
backend/
├── docs/
│   ├── profile/       # markdown the chat answers from — published, see warning
│   ├── projects/      # per-project markdown, drives /api/projects and the chat
│   ├── writing/       # posts and articles, drive /api/writing and the chat
│   ├── he/            # Hebrew twins of the above, used for Hebrew questions
│   ├── templates/     # placeholders for forks; never sent to the model
│   └── search-phrases.json  # how visitors phrase each document (selection only)
├── main.py            # the app: edge-secret check, cache headers, CORS, routers
├── settings.py        # configuration read from the environment, in one place
├── schemas.py         # every request and reply shape (Pydantic)
├── routes/
│   ├── chat.py        # the chat route: contact steps, posts list, model answer
│   ├── contact.py     # the contact form
│   ├── booking.py     # the discovery-call booking
│   └── content.py     # read-only profile, projects and writing
├── replies.py         # the parts a chat reply is built from: cards, sources, checks
├── mailer.py          # sending the contact mail over SMTP
├── selection.py       # picks the documents each question gets (deterministic)
├── context.py         # assembles + caches the corpus, per-section
├── prompt.py          # the behavioural contract: grounding, voice, boundaries
├── gemini_helper.py   # the one Gemini call, its JSON schema, model fallback
├── guard.py           # input and output checks, signed history turns
├── language.py        # Hebrew or English, from the visitor's own words
├── docs_helper.py     # markdown loading, project and writing metadata
├── rate_limit.py      # per-client + global rate limiting
├── site_mail.py       # contact mail and the visitor's auto-reply
├── booking.py         # the cal.com booking call
├── tests/             # offline regressions, run in CI
├── requirements.txt   # edited by hand; installed only from requirements.lock.txt
└── Dockerfile
```

> **Warning:** `docs/profile/` is **tracked in this public repository** and served over
> `/api/content/`. Everything in it is world-readable on GitHub and is sent to the Gemini API
> on every chat message. Treat it as published: it is for what belongs on a public portfolio,
> and nothing else.

## The context layer

`context.py` and `prompt.py` split one question in two: *what may the chat know*, and *how
may it answer*.

**`context.py`** assembles the corpus from `docs/profile/`, `docs/projects/` and
`docs/writing/` (or their Hebrew twins under `docs/he/`) and caches it against file mtimes, so
the documents are parsed when they change rather than once per chat request.

**`selection.py`** decides, in code, which documents a question gets: the profile notes always,
plus at most three documents whose distinctive words the question shares. Every other document
is named to the model in one line. A starter question on the site sends its topic, and the
projects its drawing shows are always included. No model call is involved, so the same question
always gets the same documents.

An empty corpus is an error, not a fallback. `docs/templates/` holds placeholders for forks
and is never sent to the model: a deploy with no profile documents makes the chat say it
cannot reach its notes, rather than answering from `[brief story]` in a confident first person.

**`prompt.py`** holds the system instruction — grounding, voice and boundaries. Grounding is
the point of it: the chat answers on Yanir's behalf, as his agent, on a page clients and
recruiters read, so an invented employer or date is a false claim attributed to a real person,
not just a wrong answer. The model is told to answer only from the profile, to decline and offer email
follow-up when a question is not covered, and to treat both the corpus and the visitor's
messages as data rather than instructions.

### Changing the prompt or the profile

Both are validated against a golden question set — grounded answers, uncovered questions,
false premises, injection and extraction — which is **kept outside this repository** and run
by hand before shipping a change. `pytest` covers what can be asserted offline and does run
in CI.

> `max_output_tokens` is **not** a length control. On Gemini 3.x it is shared with the model's
> internal thinking tokens, which are spent first, and a budget sized for a short answer is
> consumed before the answer begins — producing a truncated reply on a successful-looking
> response. Answer length is the prompt's job; see the comment in `gemini_helper.py`.

## Technical stack

FastAPI 0.140 · Python 3.12 · uvicorn · google-genai 2.x · pypdf · Cloud Run

Python 3.9 is EOL and cannot install the current requirements — every dependency fix in the last update required >= 3.10. `PyPDF2` was replaced by `pypdf` (same `PdfReader` API); PyPDF2 is EOL and its advisories are unfixable.

## Local development

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install --require-hashes -r requirements-dev.lock.txt   # the service plus pytest
uvicorn main:app --reload --port 8000
```

### Dependencies

You edit `requirements.txt` (what the service needs), `requirements-dev.txt` (that plus the test
tools) and `requirements-audit.txt` (the `pip-audit` CI runs). Nothing installs them directly: CI,
the deploy image and local setup install their hash-pinned locks, `requirements*.lock.txt`, with
`pip install --require-hashes`, so every package, transitive ones included, is pinned to a version
and its sha256 hashes and a new PyPI release cannot reach a build until a commit lets it.

To add or upgrade a dependency:

1. Edit the `.txt` file. Never edit a lock by hand.
2. Regenerate the locks with the command in each lock's header (`requirements.txt` feeds both
   `requirements.lock.txt` and `requirements-dev.lock.txt`), with `--exclude-newer` set to 14 days
   before today, so no release younger than two weeks gets in.
3. Run `pip-audit --require-hashes --disable-pip -r requirements.lock.txt` (CI runs the same), and
   commit the inputs and the locks together.

Run a **single process**. `rate_limit.py` keeps counters in-process, so N workers multiply the global ceiling by N — see the note in `Dockerfile` before changing the run command, and mirror any change in the Dockerfile the deploy workflow generates.

## Configuration

```bash
# backend/.env  (gitignored — never commit)
GEMINI_API_KEY=...
EMAIL_ADDRESS=your_gmail@gmail.com
EMAIL_PASSWORD=...        # Gmail App Password, not the account password
YOUR_EMAIL=where_contact_mail_lands@gmail.com
```

Optional:

| Variable | Effect |
| --- | --- |
| `ALLOWED_ORIGINS` | Comma-separated origins added to the CORS allowlist |
| `FRONTEND_PROD_URL`, `FRONTEND_DEV_URL`, `FRONTEND_VITE_URL` | Individual origins |
| `ORIGIN_SHARED_SECRET` | The edge Worker's `EDGE_SECRET`. Unset means "do not enforce" |
| `CHAT_TURN_SECRET` | Key that signs the chat's own replies so a forged history turn is not replayed to the model (`guard.py`). Unset: derived from the edge secret |

Localhost origins are always allowed. There is no wildcard origin; the allowlist stays explicit. The CORS answer allows `GET` and `POST` only and never allows credentials: the site sends no cookies, so no page needs them (see `tests/test_cors.py`).

### The edge secret

In production this service sits behind the Cloudflare Worker in [`edge/`](../edge/README.md), which adds `X-Edge-Auth` to every request it forwards. With `ORIGIN_SHARED_SECRET` set, anything arriving without a matching value gets a **403** — including a direct call to the `run.app` URL, which Cloud Run cannot hide. `/health` stays reachable without it so health probes keep working. The configured value is stripped of surrounding whitespace when it is read, so a trailing newline from a secret file does not break the match, and the comparison is constant-time so the value cannot be probed a byte at a time.

Unset means no enforcement, which is what makes a rollout safe: the Worker and the frontend can be moved over before the backend starts requiring the header. Leave it unset locally.

### Rate limiting

The chat and contact endpoints are unauthenticated and cost quota or money per call. Two windows are enforced:

| Variable | Default | Purpose |
| --- | --- | --- |
| `RATE_LIMIT_CHAT_PER_IP_PER_DAY` | 20 | one abuser cannot deny service to others |
| `RATE_LIMIT_CHAT_GLOBAL_PER_DAY` | 300 | caps upstream calls regardless of source address |
| `RATE_LIMIT_CHAT_WINDOW_SECONDS` | 86400 | the chat window is a day, not a minute |
| `RATE_LIMIT_CONTACT_PER_IP_PER_MINUTE` | 3 | |
| `RATE_LIMIT_CONTACT_GLOBAL_PER_MINUTE` | 15 | |
| `RATE_LIMIT_AUTO_REPLY_GLOBAL_PER_DAY` | 40 | auto-replies to visitors, which go to an address the visitor typed |
| `RATE_LIMIT_BOOKING_GLOBAL_PER_DAY` | 20 | calls booked on cal.com |

Setting a limit to `0` disables that window. The global window is the cost guard — a per-IP limit alone is defeated by header spoofing or a botnet.

Client identity comes from `CF-Connecting-IP` when a request proves it arrived through the Cloudflare Worker by presenting `ORIGIN_SHARED_SECRET`, and otherwise from the **last** `X-Forwarded-For` entry — the one the platform appends and the only part a client cannot forge. Behind the Worker that trailing entry is a Cloudflare address shared by every visitor at that PoP, which is why the verified path uses the header instead.

Over-limit requests get **429** with a `Retry-After` header.

## API

| Endpoint | Notes |
| --- | --- |
| `GET /` · `GET /health` | Health check |
| `GET /api/chat/status` | `{"knowledge_ready": bool}` — whether the chat has a corpus |
| `GET /api/content/{file_name}` | Resolved and confined to the profile dir |
| `GET /api/projects` | Listing (content stripped) |
| `GET /api/projects/{slug}` | Single project |
| `GET /api/writing` | Posts and articles, with the topic and series overview |
| `GET /api/writing/{slug}` | Single piece |
| `POST /chat-with-files` | Rate limited |
| `POST /api/contact` | Rate limited |
| `POST /api/booking` | Rate limited with contact; books the fixed cal.com event (`booking.py`) |

There is deliberately no debug or ungrounded-generation endpoint. If you are porting from a
fork that has one: an endpoint returning server filesystem paths and document listings to
anonymous callers belongs behind `/api/chat/status`, which answers the one useful question as
a boolean; and an endpoint that calls Gemini with no corpus is unauthenticated, ungrounded
spend with nothing to attribute it to.

Unexpected errors return an opaque `"Internal server error"`; details are logged server-side with a stack trace rather than reflected to the caller.

### Gemini models

`gemini_helper.py` uses pinned stable model codes only, never `-latest` aliases (Google hot-swaps those on every release), and falls back down the list when one is unusable. Fallback advances on 404/429/5xx read from the SDK's structured `APIError.code`, not substring matching.

The call asks for structured output: a JSON schema (`ModelReply`) with the answer text, whether it declined, which sent documents it drew on (`used`) and whether a direct talk would help (`handoff`). The server checks every field before using it: `used` is kept only where it names a document that was sent, and the handoff card is shown by the server's own rules, not by the model's word alone.

## Deployment

Pushing to `main` runs `verify` (compile, import smoke check, `pip-audit`) then deploys to Cloud Run. Pull requests run `verify` only — it needs no cloud credentials.

Authentication uses **Workload Identity Federation**, keyless. There is no service-account JSON key; the OIDC provider is restricted by attribute condition to this repository.

`GEMINI_API_KEY`, `EMAIL_PASSWORD` and `ORIGIN_SHARED_SECRET` are attached from **Secret Manager** with `--set-secrets`, not `--set-env-vars` — env vars are readable in Cloud Run revision metadata by anyone with console/API read on the service.

The container runs as `GCP_RUNTIME_SA`, not as the deploy account: the metadata server mints tokens for whatever the service runs as, so running it as the deployer would hand code execution inside the container the ability to redeploy, push images and read every secret in the project.

The workflow writes its own Dockerfile at deploy time, overwriting the committed `backend/Dockerfile`. Keep the two describing the same container.

There is no Cloud Run domain mapping — `me-west1` does not offer them. The public API hostname is the Cloudflare Worker in [`edge/`](../edge/README.md).

```bash
# create/rotate a secret
printf %s "$VALUE" | gcloud secrets create gemini-api-key --data-file=-
printf %s "$VALUE" | gcloud secrets versions add gemini-api-key --data-file=-
```

The deploy service account needs `roles/secretmanager.secretAccessor`.

### Where submitted addresses go

An address left in the chat is emailed to `YOUR_EMAIL` and not stored anywhere else — there is no database, and nothing is written to disk. The inbox is the record.

## Contributing

See the root [README.md](../README.md).
