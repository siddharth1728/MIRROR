# MIRROR

### Interactive Digital Twin for Software Systems

> **Simulate. Stress. Break. Understand.**
>
> MIRROR is a backend-first simulator that models how software systems behave when traffic rises, capacity changes, dependencies fail, and recovery begins — then makes those changes visible in real time.

[![Backend](https://img.shields.io/badge/Backend-FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](./backend)
[![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB?style=flat-square&logo=react&logoColor=111827)](./frontend)
[![Database](https://img.shields.io/badge/Database-SQLite-003B57?style=flat-square&logo=sqlite&logoColor=white)](./backend/database.py)
[![Realtime](https://img.shields.io/badge/Realtime-WebSocket-111827?style=flat-square)](./backend)
[![Tests](https://img.shields.io/badge/Tests-25%20passing-2ea44f?style=flat-square)](./tests)

---

## What is MIRROR?

Most backend systems are easy to understand when everything is healthy.

The interesting part starts when **one component changes**.

A database slows down.

A queue fills.

A service reaches capacity.

Latency climbs.

Requests time out.

An upstream service starts degrading even though it was never the original problem.

**MIRROR makes that chain observable.**

Instead of requiring a real distributed production environment, MIRROR creates a **deterministic simulation of one**. You can change traffic, latency, capacity, and faults inside a software topology and observe the resulting system state through:

- service health
- utilization
- queue depth
- latency
- error rate
- request traces
- event streams
- dependency propagation
- recovery

The goal is not to replace Kubernetes, AWS, or a production observability platform.

The goal is to make **backend system behavior understandable and testable**.

---

## The core idea

```text
                         USER REQUESTS
                              │
                              ▼
                       ┌──────────────┐
                       │ API GATEWAY  │
                       └──────┬───────┘
                              │
                    ┌─────────┴─────────┐
                    ▼                   ▼
              ┌──────────┐       ┌────────────┐
              │   AUTH   │       │   ORDERS   │
              └──────────┘       └──────┬─────┘
                                        │
                                        ▼
                                 ┌────────────┐
                                 │  DATABASE  │
                                 └────────────┘

        traffic ↑ → load ↑ → queue ↑ → latency ↑ → errors ↑
```

MIRROR turns that chain into an interactive experiment.

---

# 30-second recruiter demo

The project is designed to be understandable from the UI without opening the code.

### 1. Start healthy
Run a normal simulation and observe stable metrics.

### 2. Push the system
Increase traffic or reduce service capacity.

### 3. Break a dependency
Inject a database failure.

### 4. Watch the cascade
Observe database failure propagate to Orders and then the API layer.

### 5. Inspect the evidence
Open metrics, request traces, event history, and incident analysis.

### 6. Recover
Restore the dependency and watch the system return toward a healthy state.

### One-click Demo Mode

```text
NOMINAL
   ↓
TRAFFIC SURGE
   ↓
DATABASE SATURATION
   ↓
QUEUE BACKLOG
   ↓
CASCADING OUTAGE
   ↓
RECOVERY
```

The same backend simulation engine powers both interactive controls and the automated demo.

---

# Why MIRROR is valuable

MIRROR is built around one question:

> **What happens to the rest of a software system when one part of it changes?**

That turns common backend concepts into observable behavior.

| Concept | What MIRROR shows |
|---|---|
| Capacity | When a service approaches saturation |
| Queues | How backlog grows under overload |
| Latency | How response time changes under pressure |
| Dependencies | How one component affects another |
| Fault injection | What happens when a service breaks |
| Request tracing | Where a request spends its time |
| WebSockets | Live state without polling |
| Persistence | Historical simulations and events |
| Recovery | How the system returns toward baseline |

---

# Architecture

```mermaid
flowchart LR
    UI["React + Vite\nInteractive Lab"]
    API["FastAPI\nREST + WebSocket"]
    MODEL["Pydantic\nAPI Contracts"]
    SIM["Simulation Engine\nTraffic • Queue • Latency • Errors"]
    CHAOS["Failure & Recovery\nPropagation Controller"]
    EVENTS["Event Ledger\nEvents + Logging"]
    DB["SQLAlchemy ORM\nSQLite"]

    UI <-->|HTTP + WebSocket| API
    API --> MODEL
    MODEL --> SIM
    MODEL --> CHAOS
    SIM --> EVENTS
    CHAOS --> EVENTS
    SIM --> DB
    CHAOS --> DB
    EVENTS --> DB
```

### Backend-first by design

The frontend does **not** maintain a second copy of the simulation logic.

The backend owns:

- system state
- simulation rules
- failure propagation
- metrics
- events
- persistence

The frontend primarily does:

```text
control → call backend → receive state → visualize
```

That separation is intentional.

---

# Backend internals

```text
backend/
├── main.py           # FastAPI application + routes
├── models.py         # Pydantic schemas and validation
├── db_models.py      # SQLAlchemy ORM models
├── database.py       # Engine, sessions, DB dependency
├── simulator.py      # Simulation + request-flow logic
├── events.py         # Persistent system events
└── logger.py         # Structured application logging
```

### Core execution flow

```text
REST / WebSocket request
        ↓
Pydantic validation
        ↓
Current system state
        ↓
Simulation engine
        ↓
Dependency propagation
        ↓
Metrics + events + traces
        ↓
SQLite persistence
        ↓
Frontend telemetry
```

---

# What is actually being simulated?

MIRROR uses a deterministic model so the same inputs produce explainable results.

At a high level:

```text
traffic / capacity
       ↓
   utilization
       ↓
 queue pressure
       ↓
    latency
       ↓
 timeout / error probability
       ↓
 dependency impact
       ↓
 overall system health
```

The UI is therefore not displaying arbitrary numbers. It is visualizing the state produced by the backend model.

---

# Failure propagation

Example: the database goes down.

```text
DATABASE DOWN
      │
      ▼
ORDERS cannot complete dependency calls
      │
      ▼
ORDER latency increases / requests fail
      │
      ▼
API becomes degraded
      │
      ▼
SYSTEM HEALTH ↓
```

MIRROR records this chain as backend events and surfaces the causal path in the incident view.

---

# Real-time telemetry

WebSocket endpoint:

```text
/ws/simulation
```

The backend streams live state such as:

```json
{
  "system_health": "healthy",
  "total_latency": 60.0,
  "bottleneck_service": "Database",
  "traffic": 100.0,
  "service_states": [
    {
      "id": "database",
      "name": "Database",
      "health": "healthy",
      "utilization": 0.42,
      "queue_size": 0,
      "error_rate": 0.0
    }
  ]
}
```

> **The backend calculates the state. The frontend renders the state.**

---

# API surface

### Systems

```text
GET  /health
GET  /systems
GET  /systems/{id}
GET  /systems/{id}/status
```

### Simulation

```text
POST /simulate
POST /simulate/request
GET  /simulations
GET  /simulations/{id}
```

### Chaos & recovery

```text
POST /simulate/failure
POST /simulate/recover
```

### Observability

```text
GET  /events
WS   /ws/simulation
```

Interactive Swagger/OpenAPI documentation is available at:

```text
/docs
```

---

# Persistence

MIRROR uses SQLAlchemy with SQLite for a simple local setup.

Persisted data includes:

- systems
- services
- dependencies
- simulation runs
- events

Tests use isolated in-memory SQLite so the suite remains fast and repeatable.

SQLite is intentional for this project's current scope. SQLAlchemy keeps the persistence layer replaceable if a future version needs PostgreSQL or multi-instance deployment.

---

# Reliability & validation

The backend validates cases such as:

- negative traffic
- invalid failure types
- duplicate service IDs
- invalid service references
- invalid dependency edges
- missing systems or services

The API also provides consistent error responses and structured logs for simulations, failures, recovery, validation errors, and unexpected exceptions.

---

# Testing

MIRROR currently has **25 automated backend tests**.

Coverage includes:

- health and metadata endpoints
- system/preset retrieval
- normal and overloaded simulations
- request success/failure flows
- fault injection
- recovery
- event generation
- WebSocket streaming
- simulation history
- system status
- validation failures
- structured logging
- CORS behavior
- OpenAPI/Swagger availability

Run the suite:

```bash
python -m pytest -v
```

Current verification:

```text
25 passed
```

---

# Tech stack

### Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- SQLite
- WebSockets
- pytest

### Frontend

- React
- Vite
- JavaScript
- CSS

### Core engineering concepts

- REST API design
- request validation
- dependency graphs
- deterministic simulation
- load/queue modeling
- failure propagation
- distributed request tracing
- event-driven updates
- real-time telemetry
- persistence
- automated testing

---

# Project structure

```text
MIRROR/
├── backend/
│   ├── main.py
│   ├── models.py
│   ├── db_models.py
│   ├── database.py
│   ├── simulator.py
│   ├── events.py
│   └── logger.py
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vercel.json
│
├── tests/
│   └── test_backend.py
│
├── requirements.txt
├── requirements-dev.txt
├── render.yaml
├── Procfile
└── README.md
```

---

# Run locally

## Prerequisites

- Python 3.10+
- Node.js 18+
- npm

## Backend

```bash
git clone https://github.com/siddharth1728/MIRROR.git
cd MIRROR

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

uvicorn main:app --app-dir backend --reload --port 8000
```

Backend: `http://localhost:8000`

Swagger: `http://localhost:8000/docs`

## Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend: `http://localhost:5173`

---

# Engineering decisions

### Why FastAPI?
Typed API contracts, automatic OpenAPI documentation, Pydantic validation, and clean async/WebSocket support without a large framework surface.

### Why deterministic simulation?
A learning and demonstration system should be reproducible. Identical inputs should produce understandable outcomes instead of demo-only randomness.

### Why WebSockets?
Simulation state changes continuously. Streaming the state from the backend avoids turning the frontend into a polling loop.

### Why SQLite?
The project remains easy to clone and run without a separate database server. SQLAlchemy keeps the persistence layer replaceable later.

### Why separate Pydantic and SQLAlchemy models?
API contracts and persistence models solve different problems. Keeping them separate makes validation and database behavior easier to reason about.

### Why keep the frontend simple?
Because MIRROR is **backend-first**. The UI exists to make the backend observable, not to bury it under frontend complexity.

---

# What MIRROR demonstrates

MIRROR is not trying to prove that a student can assemble as many technologies as possible.

It demonstrates a more useful engineering skill:

> **Model a system → define its behavior → expose it through APIs → persist its state → stream telemetry → test failure cases → make the behavior understandable through UI.**

That is the core idea behind the project.

---

# Roadmap

Possible future directions, deliberately kept outside the current scope:

- PostgreSQL for multi-instance deployments
- richer topology editing
- additional queueing models
- load-test and benchmark tooling
- larger fault libraries
- deeper distributed-system simulations

---

# Built by

**G Siddharth Reddy** — engineering student exploring backend development, distributed systems, and software architecture through hands-on projects.

> **Make difficult backend behavior visible enough that you can understand it.**

---

## Repository

https://github.com/siddharth1728/MIRROR

For a technical deep dive, start with `backend/simulator.py` and follow the flow into `main.py`, `events.py`, and `database.py`.