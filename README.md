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
