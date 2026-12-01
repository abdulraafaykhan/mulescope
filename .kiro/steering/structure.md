---
inclusion: always
---

# Structure

## 3. Architecture, MVC and SOLID

The backend is layered. Dependencies point **inward only**: controllers call services, services call repositories and agents, nothing in `domain` imports FastAPI, PyMongo or LangGraph.

| Layer | MVC role | Lives in | Responsibility | May import |
| --- | --- | --- | --- | --- |
| Domain | Model | `domain/` | Pydantic entities, enums, value objects, pure scoring and metric functions | stdlib, pydantic |
| Repositories | Model | `repositories/` | All MongoDB access, one class per collection, behind abstract interfaces | domain |
| Services | Model (use cases) | `services/` | Business flows: detect alerts, run a case, apply analyst decision, build report | domain, repository interfaces |
| Agents and graph | Model (AI) | `agents/`, `graph/` | LangGraph state, nodes, edges, prompts, tools | domain, services, repository interfaces |
| Controllers | Controller | `api/routers/` | Thin HTTP handlers: validate, call one service, return a schema. No logic. | services, schemas |
| Schemas | View contract | `api/schemas/` | Request and response DTOs, separate from domain entities | domain |
| UI | View | `frontend/` | React app. Talks only to `/api/v1` and the SSE stream. | API only |
| Composition root |  | `core/container.py` | Builds repositories, services, LLM providers and the compiled graph, and injects them with FastAPI `Depends` | everything |

**SOLID, as concrete rules the code must follow**

- **Single responsibility.** One reason to change per class. A node does one thing. A repository only touches its own collection. A router has no business logic.
- **Open/closed.** New signals, actions and typologies are added by registering a class or a YAML entry, never by editing an `if/elif` chain. Use a **signal registry** (`@register_signal`) and an **action playbook** loaded from `config/playbook.yaml`.
- **Liskov.** Every `LLMProvider` (Groq, Gemini, Template fallback) and every repository implementation is substitutable behind its interface, and the tests prove it with the same contract suite.
- **Interface segregation.** Small interfaces: `AlertRepository`, `CaseRepository`, `TransactionQueryPort`, `AuditSink`, `LLMProvider`. A service depends only on the ports it uses.
- **Dependency inversion.** Services and graph nodes receive their dependencies through constructors or `RunnableConfig`. No global clients, no `import db` inside a node.

**Other design rules**

- **Agent tools are read-only ports** over a narrow query API (`get_account_profile`, `get_flow_metrics`, `get_counterparties`). Agents never receive a raw database handle and can never read the `ground_truth` collection.
- **Typed everywhere.** Pydantic models for all state, tool inputs and outputs, and structured LLM output (`with_structured_output`). Free-form text is only allowed in narrative fields.
- **Errors.** A small exception hierarchy (`DomainError`, `NotFound`, `PolicyViolation`, `LLMUnavailable`) mapped to HTTP codes in one handler.
- **Idempotency.** Running a case twice for the same alert and graph version reuses or replaces the previous run, never duplicates it.

## 4. Folder and file structure

Create exactly this layout. Every module gets a module docstring explaining its role and who calls it.

```text
./                            # repository root (no mulescope/ subfolder)
├── pyproject.toml            # uv project, scripts: seed, dev, evals, eval-baseline, check-policy, smoke
├── docker-compose.yml        # local MongoDB 7 only
├── .env.example
├── README.md                 # architecture diagram, setup, eval results, scope, where things live
├── config/
│   ├── llm.yaml              # models, temperatures, limits per agent
│   ├── scoring.yaml          # signal weights and thresholds
│   ├── playbook.yaml         # verdict/signal -> action mapping
│   ├── scenarios.yaml        # planted scenario counts and parameters
│   └── evals.yaml            # eval pass marks
├── backend/
│   └── app/
│       ├── main.py           # FastAPI app factory, lifespan, graph compile
│       ├── core/             # settings, container and wiring (DI), logging, errors, clock, config loaders
│       ├── domain/           # enums, metrics, pure functions
│       │   ├── signals/      # all_signals.py (risk signals and mitigators) + registry
│       │   └── policy/       # scoring.py, disposition.py (with typologies), action planner
│       ├── repositories/     # ports.py + mongo/ implementations
│       ├── services/         # detection, case_runner (with event bus), metrics, read models, observability
│       ├── agents/           # template_* and live_* versions of the four agents, flow_tools.py
│       │   └── prompts/      # versioned prompt files, one per agent
│       ├── graph/            # state.py, nodes/, builder.py (with edges), checkpoint.py
│       ├── llm/              # providers, client, cache, call recorder, factory
│       └── api/
│           ├── routers/      # cases, resources (alerts, accounts, actions, audit, runs, evals), observability, system
│           ├── schemas/      # request/response DTOs
│           └── deps.py
├── datagen/                  # synthetic data package (own command: uv run seed)
│   ├── seed.py
│   ├── factories/            # customers, accounts, background transactions
│   ├── scenarios/            # planted scenario classes (mule_and_dormant, seller_and_ambiguous, group)
│   ├── writers.py            # bulk insert documents
│   └── validate.py           # post-seed sanity checks
├── evals/                    # run.py (uv run evals), harness, scoring, baseline and fixtures/, check_policy, smoke
├── tests/
│   ├── unit/                 # config, settings, logging, guards, LLM wiring, eval layer
│   ├── integration/          # bootstrap, indexes, slow eval pipeline
│   └── conftest.py
└── frontend/
    └── src/
        ├── app/              # router, providers, layout
        ├── features/         # queue, case-workspace, flow-graph, agents, actions, audit, account, evaluation, observability
        ├── components/ui/    # shared UI primitives
        ├── lib/              # api client, sse hook, formatters (INR, IST, masking)
        ├── styles/           # tokens.css, tailwind config
        └── types/            # API types (hand-written, see PROGRESS.md)
```

**File rules**

- One class or one cohesive set of functions per file, under about 250 lines. Split when larger.
- Names describe behaviour: `rapid_exit_signal.py`, not `utils2.py`. No `utils.py` or `helpers.py` dumping grounds.
- Every public function and class has a docstring stating purpose, inputs, outputs and failure modes. Comments explain **why**, not what.
- Frontend types come from the backend OpenAPI schema (`openapi-typescript`), never hand-copied.
