---
title: Vera Bot — magicpin AI Challenge
emoji: 🤖
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# Vera Bot — magicpin AI Challenge submission

A highly deterministic, rule-based composer for the magicpin Vera challenge. Builds WhatsApp messages to Indian merchants (and their customers) by routing each trigger through a decision engine and a family-specific template slot-filling system.

> **Solo submission.** Challenge submission window closes **2 May 2026, 11:59 PM IST.**
> Bot must remain reachable through **5 May 2026** for adaptive-injection scoring.

## What it does (the 5 endpoints)

| Endpoint | Purpose |
| --- | --- |
| `GET  /v1/healthz` | Liveness + how many contexts are loaded |
| `GET  /v1/metadata` | Team identity + approach for the judge |
| `POST /v1/context` | Idempotent push of category / merchant / customer / trigger contexts (disk-persisted) |
| `POST /v1/tick` | Periodic wake-up — bot picks active triggers + composes messages deterministically |
| `POST /v1/reply` | Handles inbound reply from simulated merchant/customer via state machine |
| `POST /v1/teardown` | Optional, wipes state at end of test |

## Architecture (Rule-based & Deterministic)

```
  Judge harness ─push contexts──► /v1/context ──► in-memory + disk-backed store
                 ─tick──────────► /v1/tick    ──► compose_many (orchestrator) ─┐
                                                          │                    │
                                                  core/decision.py
                                                  (urgency desc, dedupe by
                                                  merchant, recent-contact
                                                  demotion, cap at 5)
                                                          ▼
                                                  core/templates.py
                                                  (slot-filling per family)
                                                          ▼
                                                  categories/ handler
                                                  (voice/taboo validation)
                                                          ▼
                                                  action JSON ◄────────────────┘
                                                          │
                                                          ▼
                                                  recorded in conv_store

                 ─reply─────────► /v1/reply   ──► state detectors
                                                  (auto-reply / intent / hostile)
                                                          ▼
                                                  compose.reply_for ──► template action
```

The system is organized into a modular `app/` package:
- **`app/api/`** — `schemas.py` for strict Pydantic v2 validation + `routes.py` for the thin FastAPI endpoints.
- **`app/core/`** — The Brain. Contains the pure `compose.py` function, the `decision.py` triage engine, and the 8-family `templates.py` slot-filling system.
- **`app/categories/`** — Vertical-specific handlers (dentists, salons, restaurants, gyms, pharmacies) for tone and vocabulary validation.
- **`app/state/`** — `store.py` providing in-memory context/conversation tracking with `/tmp/vera-state` disk snapshotting.

## How this maps to the official 5-dimension rubric

| Rubric dimension | What this bot does |
| --- | --- |
| **Decision quality** | `decision.py` does explicit triage: urgency desc sort, internal-before-external, per-merchant dedupe (no double-messaging), demotes merchants contacted in the last 4 hours, caps at 5 messages per tick. Restraint scores higher than spam. |
| **Specificity** | Templates are explicitly crafted to pull verifiable numbers, dates, and sources from the contexts. |
| **Category fit** | Validated via `app/categories/`. The template output is checked against category-specific taboo terms and voice rules. |
| **Merchant fit** | Slots are filled with the merchant's exact details (owner name, active offers, performance stats) and language preferences (Hindi-English mix). |
| **Engagement compulsion** | Hand-crafted templates designed around the official engagement levers (proof / urgency / curiosity / simple yes/no). |

## Replay-test handling (top-10 only, per challenge phase 4)

| Scenario | Detection | Action |
| --- | --- | --- |
| **Auto-reply hell** | `store.is_auto_reply` matches WA-Business canned phrases ("Thank you for contacting...", "automated assistant") + 3rd verbatim repetition | Send one human-targeted nudge on first detection; `end` on second detection |
| **Intent transition** | `store.is_affirmative_intent` matches "yes", "ok", "lets do it", "go ahead", "haan", etc. | Template switches to ACTION mode, promising next steps or a drafted message |
| **Hostile / off-topic** | `store.is_hostile` matches "stop messaging", "spam", "useless", "band karo" | Hard-coded polite exit |

## Local run

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 7860 --reload
```

Run the unit and endpoint tests to verify determinism and API flow:

```bash
python -m tests.test_compose
python -m tests.test_determinism
python -m tests.test_endpoints
```

For real scoring, run the official judge:

```bash
# Edit judge_simulator.py: BOT_URL=http://localhost:7860 + your scoring LLM key
python judge_simulator.py
```

## Deployment — HuggingFace Spaces

**HF Spaces caveat:** free Spaces can occasionally restart (no persistent disk guarantee). Mitigation: this bot persists the context store to `/tmp/vera-state/` on every push. If a worker restarts mid-test, contexts are rebuilt on startup.

### Deploy steps

1. Create a Space at <https://huggingface.co/new-space>
   - SDK: **Docker**
   - Visibility: Public
   - Hardware: CPU basic (free)
2. Push this repository to the HF remote:
   ```bash
   git push https://huggingface.co/spaces/YOUR_USERNAME/SPACE_NAME main
   ```
3. Wait for build (~3-5 min). Public URL: `https://YOUR_USERNAME-SPACE_NAME.hf.space`
4. Verify:
   ```bash
   curl https://YOUR_USERNAME-SPACE_NAME.hf.space/v1/healthz
   ```
5. Submit that URL on the magicpin portal. Wake the Space by hitting `/v1/healthz` right before the judge starts.

### HF Spaces quirks to know

- Spaces expose port **7860** by default; the Dockerfile already binds to it.
- `--workers 1` in the Dockerfile is required — multi-worker uvicorn shards the in-memory context store across processes. Single worker keeps everything consistent.

## Knobs

| Var | Default | Notes |
| --- | --- | --- |
| `TEAM_NAME` | `GrowthGenie` | shown in `/v1/metadata` |
| `TEAM_MEMBERS` | `Deepika Chintamreddy` | comma-separated for multiple |
| `CONTACT_EMAIL` | `deepikachintamreddy447@gmail.com` | |
| `VERA_PERSIST_DIR` | `/tmp/vera-state` | where contexts.json is written |

## Files

```
.
├── app/                  Modular package
│   ├── api/              Routes & Pydantic schemas
│   ├── core/             The brain: compose.py, decision.py, templates.py
│   ├── categories/       Vertical handlers (dentists, salons, etc.)
│   ├── state/            Context and conversation stores
│   └── main.py           FastAPI server entry
├── dataset/              Challenge seed data
├── examples/             Case studies and examples
├── tests/                Unit, determinism, and endpoint tests
├── Dockerfile            HF Spaces compatible (port 7860, single worker)
├── requirements.txt      fastapi / uvicorn / httpx / pydantic
├── judge_simulator.py    Official LLM-powered judge simulator
└── README.md             This file
```
