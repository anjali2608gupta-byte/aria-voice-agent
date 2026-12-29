# Aria: a voice support agent for Aura Skincare

Aria answers order, cancellation, return and policy questions by voice, in English, Hindi and Hinglish. A support manager controls how she sounds and reviews every call.

**Live app:** https://aria-voice-agent-nine.vercel.app (Chrome, allow the microphone, no login)
**Call history and dashboard:** `/calls`, or the "Past calls" button

## Try it in two minutes

1. Press **Start Call**.
2. Say: "My order is ORD one zero three, last digits one one seven seven."
3. Say: "Cancel it." Aria asks you to confirm before cancelling.
4. Open **Test orders**: ORD-103 now shows as Cancelled.
5. Open **Past calls** after ending the call.

The same **Test orders** box lists all sample orders and phone digits. A call ends on its own after 3 minutes.

## What it does

**Conversation**
- Hands-free voice, with interruptions (a single word such as "ji" does not cut Aria off)
- Replies in the customer's language
- Checks in once after silence, then ends the call
- Listening / Thinking / Speaking status, and response time for each reply

**Manager controls**
- Speed (0.7x to 1.3x), tone, voice with preview, language, reply length, custom instructions
- Changes apply during a call from the next reply, are saved in the browser, and can be reset

**Guardrails and tools**
- `get_order_details`, `cancel_order`, `transfer_to_human`
- The code, not the prompt, refuses to share or cancel an unverified order, or to cancel one that is not Processing
- Verification locks after three failed attempts
- Human handoff screen with customer, order, reason and summary

**Records**
- Transcript with timestamps, tools used and a structured record, saved to Supabase

## Extra feature: manager dashboard (Option A)

It helps the support manager who cannot read every transcript. It shows calls handled, the share resolved, the top three reasons and the calls that need follow-up. I chose it because it turns the call records the app already saves into a short list of what to act on.

## Architecture

```mermaid
flowchart LR
  B[Browser<br/>Next.js on Vercel] -- token request --> T[/api/token/]
  B <-- audio and data --> L[LiveKit Cloud]
  L <--> A[Python agent<br/>LiveKit Agents]
  A --> S[Sarvam<br/>STT, LLM, TTS]
  A --> O[orders.py<br/>mock orders and rules]
  A -- call record --> D[(Supabase)]
  B -- /calls page, server side --> D
```

| File | Job |
|---|---|
| `agent.py` | Voice pipeline, prompt, settings, tools, silence and time limits |
| `orders.py` | Order data, verification and cancellation rules |
| `record.py` | Builds and saves the call record |
| `web/components/app/` | Control panel, status, test box, handoff screen |
| `web/app/calls/page.tsx` | History and dashboard |
| `web/app/api/token/route.ts` | LiveKit token and rate limit |

The `web/` folder started from LiveKit's `agent-starter-react` template.

## Setup

You need Python 3.10+, Node.js, pnpm, the LiveKit CLI, and free accounts on LiveKit Cloud, Sarvam and Supabase.

**1. Database.** Run this in the Supabase SQL editor:

```sql
create table calls (
  call_id text primary key,
  created_at timestamptz not null default now(),
  customer_intent text,
  order_id text,
  customer_verified boolean not null default false,
  resolution_status text,
  tools_used jsonb not null default '[]',
  handed_off_to_human boolean not null default false,
  language text,
  customer_sentiment text,
  voice_settings jsonb not null default '{}',
  call_summary text,
  transcript jsonb not null default '[]'
);
alter table calls enable row level security;
```

**2. Keys.** Copy `.env.example` to `.env` and fill it in. Copy `web/.env.example` to `web/.env.local`, add the three LiveKit values, then add `SUPABASE_URL` and `SUPABASE_SECRET_KEY`. Leave `AGENT_NAME` empty.

**3. Agent** (Windows; on macOS or Linux use `source .venv/bin/activate`):

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python agent.py dev
```

**4. Website**, in a second terminal:

```bash
cd web
pnpm install
pnpm dev
```

Open http://localhost:3000.

**Deploy:** `lk agent deploy` for the agent (first time: `lk agent create --secrets-file .env`). Import the repo in Vercel with root directory `web` and add the same five variables as `web/.env.local`.

**Tests** for the order rules (no API credits needed): `python test_orders.py`

## Known limitations

- **`/calls` has no login.** Anyone with the link can read all transcripts. The data is mock, but a real product needs authentication.
- Policies for spoken answers live in the prompt. Custom instructions are told they cannot override them, but a language model can still be talked round. Cancellation rules are safe because they are enforced in code.
- At the cancel step, code checks that the customer spoke again; the model decides whether it was a "yes".
- Cancelled orders are remembered per browser, not on a server.
- The handoff is simulated. Its reason and summary are shown live but not stored as separate fields in history.
- Hindi typed in Roman letters by speech recognition would be treated as English.
- `call_id` is the LiveKit job ID, not a running number.
- The rate limit is held in memory and resets when the server restarts.
- The demo runs on free tiers: if the speech credit runs out, calls stop working.
