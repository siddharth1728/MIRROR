# MIRROR — Interactive Digital Twin for Software Systems

> A deterministic architecture simulator and distributed systems digital twin. MIRROR models traffic dynamics, cascading service degradation, bottleneck formation, and chaos recovery across customizable software topologies in real time.

---

## 1. What MIRROR Is

**MIRROR** is a digital twin for distributed software architectures. It simulates how microservices, queues, databases, and APIs behave under variable load, resource constraints, and fault injection. Rather than requiring expensive distributed infrastructure or artificial mock delays, MIRROR provides an observable, deterministic simulation sandbox.

---

## 2. Why It Exists

Modern backend systems fail in complex, cascading ways: a slow database saturates thread pools, fills upstream queues, causes HTTP 504 timeouts at the API gateway, and triggers thundering herds. 

MIRROR exists to:
- **Visualize Failure Propagation**: Safely observe how downstream outages cascade upstream through dependency graphs.
- **Demystify Bottlenecks**: Quantitatively identify which node saturates first when traffic spikes.
- **Deterministic Chaos Engineering**: Test failure modes (`service_down`, `high_latency`, `reduced_capacity`) with mathematically repeatable outcomes.
- **Accelerate Engineering Insights**: Allow engineers and interviewers to understand distributed failure patterns in under 30 seconds.

---

## 3. Backend Architecture Diagram

```mermaid
flowchart TD
    Client["Client / Frontend UI\n(React + Vite)"]

    subgraph "FastAPI Backend Service (:8000)"
        Router["FastAPI Router / REST API\n(HTTP & WS Endpoints)"]
        Validation["Pydantic Layer\n(Input Validation & Schemas)"]
        
        subgraph "Simulation Engine"
            SimCore["Simulator Core (simulator.py)\n- Traffic Load Modeling\n- Latency & Queue Calculus\n- Graph Dependency Traversal"]
            ChaosEngine["Chaos & Recovery Controller\n- Fault Injection\n- Cascading Impact Propagation\n- State Restoration"]
        end

        subgraph "Observability & Event Bus"
            EventLogger["Event Bus (events.py)\n- Event Recording\n- Structured Logging"]
            WSStreamer["WebSocket Telemetry Streamer\n(/ws/simulation)"]
        end

        subgraph "Persistence Layer (SQLAlchemy ORM)"
            DBContext["SessionLocal / Dependency Injection"]
            SQLite[("SQLite Database\n(mirror.db / in-memory for tests)")]
        end
    end

    Client -->|"REST (POST /simulate, /failure, /recover)"| Router
    Client <-->|"Live Telemetry Stream"| WSStreamer
    Router --> Validation
    Validation --> SimCore
    Validation --> ChaosEngine
    SimCore --> EventLogger
    ChaosEngine --> EventLogger
    SimCore --> DBContext
    ChaosEngine --> DBContext
    EventLogger --> DBContext
    DBContext --> SQLite
    DBContext --> WSStreamer
```

---

## 4. Main Backend Components & Responsibilities

| Component | File | Responsibilities |
| :--- | :--- | :--- |
| **API Router & Lifespan** | `backend/main.py` | Exposes REST and WebSocket endpoints, handles CORS, configures typed exception handlers, manages application startup/shutdown. |
| **Simulation Engine** | `backend/simulator.py` | Computes service utilization, latency curves, queue depths, error rates, bottleneck detection, distributed request tracing, and chaos propagation. |
| **Domain & Validation Models** | `backend/models.py` | Defines decoupled Pydantic schemas for requests, responses, presets, events, and topology constraints. |
| **Persistence Models** | `backend/db_models.py` | SQLAlchemy ORM entity definitions for `systems`, `services`, `dependencies`, `events`, and `simulation_runs`. |
| **Database Session Manager** | `backend/database.py` | Initializes the SQLAlchemy engine, `SessionLocal` factory, declarative `Base`, and the `get_db()` dependency. |
| **Event Ledger** | `backend/events.py` | Records structured lifecycle and incident events with millisecond timestamps into the database. |
| **Structured Logger** | `backend/logger.py` | Centralized Python logging configuration with uniform formatting across all modules. |

---

## 5. API Endpoint Summary

### Core & Systems
- `GET /` — API welcome message.
- `GET /health` — Service health verification (`{"status": "ok"}`).
- `GET /systems` — Returns all predefined system architecture presets (`Basic Web App`, `E-Commerce`, `Microservices`).
- `GET /systems/{id}` — Returns a specific system topology by ID (`404` if not found).
- `GET /systems/{id}/status` — Returns calculated live health, queue size, average latency, and service breakdowns.

### Simulation & Tracing
- `POST /simulate` — Executes traffic simulation across target topology; returns per-service metrics and bottleneck service.
- `POST /simulate/request` — Simulates a single distributed request flow through each dependency hop.
- `GET /simulations` — Lists historical simulation runs (newest first).
- `GET /simulations/{id}` — Retrieves detailed metrics for a specific simulation run.

### Chaos Engineering & Observability
- `POST /simulate/failure` — Injects controlled faults (`service_down`, `high_latency`, `reduced_capacity`) and propagates cascading impacts.
- `POST /simulate/recover` — Restores a target service (or all services) back to healthy baseline specifications.
- `GET /events` — Retrieves chronologically sorted event log with severity filtering.
- `WS /ws/simulation` — WebSocket stream pushing live state snapshots every second.

---

## 6. Simulation Flow

When a traffic simulation is executed via `POST /simulate`:

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as FastAPI Router
    participant Sim as Simulator Engine
    participant DB as SQLite DB
    participant WS as WebSocket Clients

    Client->>API: POST /simulate { traffic: 450, system_id: "system-1" }
    API->>Sim: simulate_system(db, system, traffic=450)
    
    loop For each Service in Topology
        Sim->>Sim: Compute Utilization = Traffic / Capacity
        Sim->>Sim: Compute Queue Depth = max(0, Traffic - Capacity)
        Sim->>Sim: Compute Latency = Base Latency * (Traffic / Capacity)
        Sim->>Sim: Compute Error Rate = Queue / Traffic
    end

    Sim->>Sim: Isolate Primary Bottleneck & Overall Health
    Sim->>DB: Record Lifecycle Events & SimulationRun
    Sim-->>API: SystemSimulationResponse
    API-->>Client: 200 OK (Metrics, Bottlenecks, Latencies)
    Sim--)WS: Broadcast Snapshot to Active Observers
```

---

## 7. Failure Propagation Flow

When chaos injection occurs via `POST /simulate/failure`:

```mermaid
flowchart LR
    Fault["Inject Fault on Database\n(service_down)"] 
    --> DirectImpact["Database Marked DOWN\nLatency: 0ms | Errors: 100%"]
    --> GraphTraverse["Reverse Graph Traversal\nFind all Upstream Nodes"]
    --> CascadingDegrade["Orders Service & API Gateway\nMarked DEGRADED\n(Unreachable Downstream Dependency)"]
    --> EventGen["Generate Critical Alerts in Event Stream"]
    --> IncidentAnalysis["Incident Status: CRITICAL OUTAGE\nCausal Chain: Traffic -> DB -> Orders -> API"]
```

---

## 8. Database Design

MIRROR uses a relational schema with foreign keys and cascade deletions:

```mermaid
erDiagram
    SYSTEMS ||--o{ SERVICES : "contains"
    SYSTEMS ||--o{ DEPENDENCIES : "defines"
    
    SYSTEMS {
        string id PK
        string name
    }

    SERVICES {
        int pk PK
        string id_str
        string system_id FK
        string name
        float capacity
        float latency
        string health
    }

    DEPENDENCIES {
        int pk PK
        string system_id FK
        string source
        string target
    }

    EVENTS {
        string id PK
        string type
        string message
        float timestamp
        string service
    }

    SIMULATION_RUNS {
        string id PK
        string system_id
        float started_at
        float completed_at
        float traffic
        string system_health
        float average_latency
        float error_rate
        string status
    }
```

---

## 9. WebSocket Architecture

- **Endpoint**: `/ws/simulation`
- **Protocol**: Raw JSON over WebSocket.
- **Heartbeat & Cadence**: Broadcasts every 1.0 second.
- **Session Hygiene**: Each tick allocates and disposes of a dedicated `SessionLocal` database session, preventing connection pooling leaks and ensuring concurrent read consistency.
- **Payload Structure**:
  ```json
  {
    "timestamp": 1723901234.56,
    "system_id": "system-1",
    "system_name": "E-Commerce",
    "system_health": "healthy",
    "total_latency": 60.0,
    "bottleneck_service": "Database",
    "traffic": 100.0,
    "service_states": [
      {
        "id": "api",
        "name": "API Gateway",
        "health": "healthy",
        "capacity": 1000.0,
        "latency": 15.0,
        "utilization": 0.1,
        "queue_size": 0.0,
        "error_rate": 0.0
      }
    ],
    "recent_events": [...]
  }
  ```

---

## 10. Testing Strategy

The backend includes a **25-test comprehensive test suite** executed with `pytest` using an isolated in-memory SQLite database (`sqlite:///:memory:` with `StaticPool`).

### Test Suite Coverage:
- **Health & Metadata**: Endpoint connectivity and Swagger/OpenAPI spec validation.
- **Presets & Architectures**: Preset loading, retrieval, and 404 handling.
- **Simulation Calculations**: Nominal traffic, service overload thresholds, queue growth, latency inflation, and bottleneck identification.
- **Distributed Request Traces**: Successful trace propagation and broken-dependency short-circuiting.
- **Chaos & Recovery**: Direct fault injection, cascading upstream degradation, and full recovery to healthy baseline.
- **Validation**: Strict boundary checks for negative traffic, invalid failure enums, duplicate service IDs, and orphaned dependencies.
- **Concurrency & WebSockets**: WebSocket client streaming and event serialization.
- **Cross-Origin Security**: CORS header verification.

Run tests via:
```bash
.\venv\Scripts\python.exe -m pytest -v
```

---

## 11. Example Simulation Scenario

### Recruiter 30-Second Demo Scenario:

1. **Normal Baseline ($100\text{ req/s}$)**:
   - System nominal, latency $= 60\text{ ms}$, zero error rate.
2. **Traffic Surge ($420\text{ req/s}$)**:
   - Approaching Database capacity ($200\text{ req/s}$); throughput peaks and latency rises.
3. **Database Saturation**:
   - Injected `reduced_capacity` on Database; queue depth builds and warnings appear.
4. **Queue Growth**:
   - Latency spikes and upstream buffers fill.
5. **Cascading API Outage**:
   - Injected `service_down` on Database; upstream Orders and API Gateway turn degraded with $100\%$ failure rate. Incident diagnostics displays the causal propagation chain.
6. **Automated Recovery**:
   - Database recovered; system returns to healthy green state.

---

## 12. How to Run Locally

### Prerequisites
- Python 3.10+
- Node.js 18+

### 1. Backend Setup
```bash
# Clone repository
cd MIRROR

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate  # On Windows (or source venv/bin/activate on Unix)

# Install dependencies
pip install fastapi uvicorn sqlalchemy pydantic pytest httpx

# Start backend server
python -m uvicorn main:app --app-dir backend --reload --port 8000
```
Backend runs at: `http://localhost:8000` (Swagger docs at `http://localhost:8000/docs`).

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at: `http://localhost:5173`.

---

## 13. Engineering Decisions

### Why FastAPI?
- **High Concurrency & Async Support**: Built-in support for asynchronous request handlers and WebSockets on top of Starlette and Uvicorn.
- **Automatic OpenAPI Documentation**: Interactive Swagger (`/docs`) and ReDoc interfaces generated directly from Pydantic schemas.
- **Type Safety & Developer Ergonomics**: Type annotations enforce schema contracts and catch issues at development time.

### Why SQLite?
- **Zero-Dependency Portability**: Allows any recruiter or developer to clone and run the full digital twin locally without configuring Docker or Postgres instances.
- **Test Isolation**: In-memory SQLite with `StaticPool` enables test isolation with sub-second suite execution.
- **Future Scale**: Clean SQLAlchemy ORM models allow switching to PostgreSQL by updating a single connection string.

### Why WebSockets?
- **Push vs. Poll**: Replaces client-side HTTP polling with a persistent bi-directional connection, delivering sub-second telemetry updates with minimal overhead.

### Why Pydantic?
- **Decoupled Architecture**: Strict separation between persistence models (SQLAlchemy) and data transfer contracts (Pydantic).
- **Validation**: Enforces non-negative numerical bounds and validates graph topology consistency before simulation execution.

### Why Deterministic Simulation?
- **Repeatable & Explainable**: Generates consistent, explainable results derived from queuing theory ($M/M/1$ load approximation) and dependency graphs, avoiding flaky or stochastic behavior during demos.

### Why Start Simple Before Scaling?
- **Engineering Discipline**: Prioritizes clean core abstractions, solid test coverage, and a responsive user experience before introducing unnecessary distributed complexity.
