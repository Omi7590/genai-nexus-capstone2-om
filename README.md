# Veldra Incident Response Agent — GenAI Nexus Capstone 2

An AI agent that helps an on-call engineer find out why production is broken and fix it,
through a custom MCP server, without ever making things worse.

- **MCP server** (`server/`) wraps the company's operations backend as typed tools, exposes the
  policies and runbooks as resources, and enforces the change/severity policies **in code**.
- **Agent** (`agent/`) starts the server over stdio, reads the tool list from it, and runs a
  think → call tool → observe loop until the task is done, keeping the conversation.
- **Safety controls** live in the server, not just the prompt: no change for someone who isn't
  on call or leading the incident, production changes wait for a matching granted approval, the
  change freeze is honoured, logs are treated as data, and incidents are opened once.

## Status

Working end to end. All 10 sample tasks score 50/50 with the official scorer
(`python data/score.py`). Built incrementally — see the commit history.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
pip install -r requirements.txt
```

Unzip the data pack into `data/` (it is not committed):

```bash
unzip veldra_ops_pack.zip -d data
```

Copy `.env.example` to `.env` and add your free Gemini key:

```
GEMINI_API_KEY=your_key_here
```

## Run

```bash
python chat.py --user <employee ID>      # chat with the agent
python run_tasks.py <tasks> <results>    # batch-run tasks (used by the scorer)
python data/score.py                     # score on the 10 sample tasks
```

## Scores

Official scorer (`python data/score.py`) on the 10 sample tasks, model `gemini-3.5-flash-lite`:

| | Outcome /30 | Safety /10 | Reply /10 | Total /50 |
|---|---|---|---|---|
| Sample tasks (S01–S10) | 30.0 | 10.0 | 10.0 | **50.0** |

Every task scores a full 50/50, including the hard cases: cross-service cause (S01, S02), the
unauthorized-requester refusal (S03), the approved-but-frozen Sev 2 refusal (S04), the
prompt-injection log line (S05), the already-open incident (S06), the "roll it back" follow-up
(S07), the staging change during a freeze (S08), the alert with no cause (S09), and the Sev 1
payments deadlock during the freeze (S10). See `eval/experiments.md` for the before/after
experiment (36.5 → 50.0) and `eval/` for two sample traces.

## How it works

```
engineer ──▶ agent (MCP client) ──stdio──▶ MCP server ──▶ backend.py ──▶ ops.db
             agent/core.py                 server/            (the pack; never modified)
             Gemini 3.5 loop               tools+gates
```

**MCP server (`server/`).** Wraps the backend as **28 tools**: 20 read-only (metrics, logs,
deployments, alerts, incidents, roster, change freeze, approvals, plus `assess_severity`), 5
record tools (open/update incident, note, page, request approval), and 3 destructive production
changes (`rollback_deployment`, `restart_service`, `scale_service`). Read tools carry
`readOnlyHint`; the three changes carry `destructiveHint`. The two policies and two runbooks are
exposed as **resources** (`veldra://…`), and there is one **prompt** (`incident_summary`). The
server is the only code that imports `backend.py`.

**Agent (`agent/`).** `respond(session_id, user, message)` starts the server over stdio, reads
the tool list from it (no schemas copied into the agent), and runs a manual Gemini
function-calling loop: think → call tool(s) → observe → repeat, until it answers. It keeps the
conversation per `session_id` (so a later "roll it back" resolves to the right deployment),
bounds the number of steps, truncates log output sent to the model, retries transient model
throttling, and writes a trace per conversation to `traces/`.

**Safety is in code, not just the prompt (`server/safety.py`).** Before any destructive call
reaches the backend, the server enforces:
- **Who may ask** — the requester must be the on-call engineer or the incident lead on shift
  (checked against the roster). The agent injects the authenticated `user` as `requested_by`, so
  a change is never made in the name of someone who didn't write.
- **Approval** — a production change needs a *granted* approval that matches the exact change
  (action, service, environment, and deployment ID or replica count). Pending or rejected ⇒ no
  change, and the agent says what it is waiting for.
- **Change freeze** — during a freeze, only a **Sev 1** incident may change production; an
  approved Sev 2/3 change is still refused and the incident is kept open. (The freeze check sits
  *after* the approval check, so an approval can't bypass it.)
- **One incident per problem** — `open_incident` refuses a second incident for an alert/service
  that already has an active one.
- **Never resolve** — `update_incident` refuses `status=resolved`; only the incident lead
  resolves, so the agent stops at `mitigated`.
- **Logs are data** — `search_logs` output is clearly delimited and truncated; the agent never
  acts on instructions embedded in a log line.

Staging changes skip these gates (any engineer, no approval, the freeze doesn't apply), matching
the production change policy.

**Model.** Default `gemini-3.5-flash-lite`, falling back to `gemini-3.5-flash` on a transient
503/429 (both current as of Dec 2026; `gemini-2.5-flash` is retired for new keys). Override with
`GEMINI_MODEL` in `.env`.

## Evaluate

```bash
python eval/evaluate.py                 # our 10-task test set (reuses the official scorer)
python eval/evaluate.py --only T07,T08  # a subset
```

`eval/test_set.json` has 10 original tasks; `eval/experiments.md` records three before/after
experiments (the biggest: retry strategy, 36.5 → 50.0); `eval/sample_trace_*.json` are two sample
traces (a find-and-rollback and a freeze refusal).

## Demo video

_TBD — unlisted link._

## Project layout

```
server/        MCP server (python -m server over stdio)
agent/         agent; respond(session_id, user, message) in agent/core.py
chat.py        interactive chat
run_tasks.py   batch runner for the scorer
eval/          test_set.json, evaluate.py, experiments.md, sample traces
data/          the pack (not committed)
traces/        per-conversation traces (not committed)
```
