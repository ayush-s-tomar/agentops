# AgentOps — Observability for AI agents

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white) ![Database](https://img.shields.io/badge/Storage-Supabase%20Postgres-3ECF8E?logo=supabase&logoColor=white) ![CI](https://github.com/ayush-s-tomar/agentops/actions/workflows/ci.yml/badge.svg)

**[Open the AgentOps dashboard](https://agentops-dashboard.streamlit.app/)**

![AgentOps dashboard overview with synthetic demo data](assets/agentops-dashboard.webp)

AgentOps is a small observability layer for LLM-powered agents. A Python decorator records what happens at each instrumented step—duration, token counts, estimated cost, and success or failure—then stores the trace in Postgres. A Streamlit dashboard turns those records into operational signals and tracks evaluation-score changes against a rolling baseline.

The goal is focused: give an agent builder a clear way to inspect runs and notice quality or reliability changes, without replacing the agent's existing evaluation harness.

## What it includes

- **Drop-in step tracing:** `@traced` wraps synchronous Python functions without tying the instrumentation to a specific agent framework.
- **Run context:** associate multiple traced steps with a single `run_id` and agent name.
- **Operational views:** explore latency distributions, approximate spend, step outcomes, token usage, and recent errors.
- **Quality watch:** compare the latest evaluation score with the mean of recent earlier scores and flag a configurable absolute drop.
- **Useful dashboard controls:** filter by agent, time window, and status; search traces; preview up to 500 matching traces; and download every matching loaded trace as CSV.
- **Postgres persistence:** use Supabase Postgres for shared storage between instrumented agents and the dashboard.

## How it works

```text
Agent step
  └─ @traced decorator
       ├─ measures elapsed time
       ├─ reads token counts from the returned dict, when provided
       ├─ estimates cost from the model rates in tracer/trace.py
       └─ writes a trace to Supabase Postgres

Agent evaluation ── log_eval_score() ──► eval_runs table
                                          │
                                          ▼
                               Streamlit dashboard
                               charts · filters · CSV
                               rolling regression check
```

The included `examples/example_agent.py` is a **synthetic demo**: it uses randomized token counts, scores, delays, and occasional simulated failures to populate the dashboard. It does not call Groq or another LLM API. An external project can copy `tracer/` and send its own real agent telemetry to the same database; for example, this project was designed alongside [AgentLoop](https://github.com/ayush-s-tomar/agentloop). The AgentLoop implementation itself is not included here.

## Quick start

### 1. Set up the database

Create a Supabase project and copy its Postgres connection details from **Project Settings → Database**. For a deployed app, use the recommended connection string/host for your deployment environment. Put the values in `.env` locally, using `.env.example` as a template:

```dotenv
SUPABASE_DB_HOST=db.<project-ref>.supabase.co
SUPABASE_DB_PORT=5432
SUPABASE_DB_NAME=postgres
SUPABASE_DB_USER=postgres
SUPABASE_DB_PASSWORD=your_database_password
```

The application creates the `traces` and `eval_runs` tables on startup. Keep `.env` private and never commit database credentials.

### 2. Install and run

**Windows PowerShell**

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set your Supabase credentials.
python examples\example_agent.py
streamlit run dashboard\app.py
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
# Edit .env and set your Supabase credentials.
python examples/example_agent.py
streamlit run dashboard/app.py
```

Run the demo once to generate synthetic traces, then open the local URL printed by Streamlit. The demo requires a working Postgres connection because telemetry is persisted in the shared database.

### 3. Deploy the dashboard

Deploy `dashboard/app.py` on Streamlit Community Cloud and add the five `SUPABASE_DB_*` values from `.env` to the app's **Settings → Secrets** as TOML key/value entries. Streamlit secrets are bridged into environment variables by the dashboard at startup.

The dashboard handles missing credentials and connection failures with an explanatory state. It loads at most the latest 5,000 traces and 2,000 evaluation records, so **All available** means all rows in that loaded window—not an unlimited database history. The CSV includes all matching loaded traces, while the table is capped at a 500-row preview. A public dashboard may display agent names, run identifiers, error messages, and evaluation notes: deploy privately or avoid sensitive data unless that exposure is intentional. Supabase free-tier projects may pause during inactivity.

## Instrument your own agent

Copy `tracer/` into the agent project, install the dependencies listed in `requirements.txt`, and wrap the synchronous steps you want to observe:

```python
from tracer.trace import set_run_context, traced
from tracer.db import log_eval_score

@traced(step_name="research", model="llama-3.3-70b-versatile")
def research_node(state: dict) -> dict:
    result = call_your_model(state)
    return {
        "answer": result.text,
        "input_tokens": result.usage.input_tokens,
        "output_tokens": result.usage.output_tokens,
    }

def run_agent(state: dict) -> dict:
    run_id = set_run_context(agent_name="ResearchAgent")
    result = research_node(state)
    # Supply the score from your existing evaluation harness.
    log_eval_score(run_id=run_id, agent_name="ResearchAgent", score=0.87)
    return result
```

A returned dictionary with `input_tokens` and `output_tokens` enables the cost estimate. If token usage is unavailable, the trace still records latency and status. Call `set_run_context()` at the beginning of each run so its steps share the same run ID.

## Project layout

```text
agentops/
├── dashboard/app.py          # Streamlit dashboard and trace explorer
├── dashboard/trace_view.py   # Trace table preview and full filtered export
├── tracer/db.py              # Postgres schema, inserts, and queries
├── tracer/trace.py           # @traced decorator and model-cost estimates
├── eval/regression.py        # Rolling evaluation-score comparison
├── examples/example_agent.py # Synthetic two-step demo
├── tests/test_regression.py  # Database-free regression logic tests
├── tests/test_trace_view.py  # Trace preview/export behavior tests
├── .github/workflows/ci.yml  # Unit tests and syntax checks on pushes/PRs
├── requirements.txt
└── .env.example
```

## Verify the regression logic

With the project dependencies installed, run:

```bash
python -m unittest discover -s tests -v
python -m compileall -q dashboard tracer eval examples tests
```

These checks do not require a live database. A separate smoke test against a disposable Supabase/Postgres project is still needed to verify deployment-specific networking and credentials.

## Current boundaries

- **Cost is an estimate, not billing data.** Rates are approximate placeholders in `tracer/trace.py`; unknown model names use the default rate. Validate and maintain rates before making cost decisions.
- **Regression is a simple signal.** It checks whether the latest score is more than `0.10` below the mean of up to five prior scores. It does not model prompt versions, cohorts, uncertainty, or metric direction.
- **Instrumentation is synchronous.** A traced step writes directly to Postgres. This is appropriate for a low-volume portfolio project, but connection failures can affect the caller and high-throughput use would benefit from buffering or asynchronous writes.
- **The checked-in demo is synthetic.** It demonstrates the telemetry path, not live model inference. External AgentLoop integration is outside this repository.
- **No license is declared yet.** Reuse permissions are therefore not specified; add the intended license before inviting external reuse.

## Author

**Ayush Singh Tomar** · [GitHub](https://github.com/ayush-s-tomar) · [LinkedIn](https://www.linkedin.com/in/ayushsinghtomar) · [Portfolio](https://ayush-s-tomar.vercel.app)

AgentOps is the infrastructure layer in my AI portfolio: a focused tool for seeing how agent runs behave, not another chat agent.
