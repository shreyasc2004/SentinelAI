# System Design & Scalability

## A. High-Level Architecture

```text
Client App (Python SDK)
        ↓
    Load Balancer
        ↓
   FastAPI Backend
        ↓
 ┌───────────────┐
 │ Service Layer │ (LangChain AI Orchestration)
 └───────────────┘
    ↓         ↓
 PostgreSQL  LLM API (Gemini/OpenRouter)
```

## B. Component Responsibilities

1. **Python SDK**: A lightweight package overriding `sys.excepthook` to catch unhandled exceptions without crashing the user's app immediately, packaging locals/globals, and sending an async HTTP request to the backend.
2. **FastAPI Backend**: A stateless API server. It ingests errors quickly, stores the raw data, and triggers the AI analysis.
3. **LangChain Service**: Orchestrates prompts, sends data to the LLM, and parses the structured response.
4. **PostgreSQL**: The persistent state store for Projects, Error Events, and AI Resolutions.

## C. Database Design

### `projects` table
- `id` (UUID, PK)
- `name` (String)
- `api_key` (String, Indexed)

### `errors` table
- `id` (UUID, PK)
- `project_id` (UUID, FK -> projects.id)
- `error_type` (String)
- `error_message` (Text)
- `stack_trace` (Text)
- `ai_explanation` (Text, nullable)
- `ai_fix` (Text, nullable)
- `created_at` (Timestamp)

## D. API Design

### `POST /api/ingest`
- **Purpose**: Receive crash reports from SDKs.
- **Request**: JSON containing stack trace, locals, error type.
- **Response**: 202 Accepted.
- **Authentication**: Bearer token (Project API Key).
- **Bottlenecks**: High traffic spikes if a client app gets stuck in a crash loop.

### `GET /api/errors`
- **Purpose**: Fetch recent errors for the dashboard.
- **Request**: Query params for pagination/filtering.
- **Response**: JSON array of enriched error objects.

## E. Scalability

Current implementation: A single FastAPI instance connecting to a single PostgreSQL database, calling the LLM synchronously during the HTTP request.

**Scaling Path:**
1. **100 users**: Current architecture works fine.
2. **10,000 users**: The LLM calls will block too many concurrent connections. We must introduce a Message Queue (e.g., Redis/Celery). The `/api/ingest` endpoint simply saves to the DB and pushes a job to the queue, returning 202 immediately. Background workers pull jobs and call the LLM.
3. **100,000 users**: PostgreSQL connection limits will be hit. Introduce `PgBouncer` for connection pooling. Add read-replicas for the dashboard queries.
4. **1,000,000+ users**: We need to handle client applications sending millions of identical errors. We must introduce Redis at the edge to rate-limit identical errors before they hit the database or LLM.

## Interview Questions

### How would you scale this system?
"Currently, the system is a simple FastAPI monolith with PostgreSQL. As traffic grows, the main bottleneck will be the slow LLM API calls during ingestion. My first step would be decoupling ingestion from analysis by introducing a message queue like Redis/Celery. The API would instantly acknowledge the error, and background workers would handle the LLM processing."

### What happens if a client app gets stuck in a crash loop and spams the API?
"This would overload our database and our LLM API quota. We would need to implement rate limiting at the API gateway level, and more importantly, a 'deduplication' layer using Redis. If we see the same error hash 10,000 times in a minute, we drop the payload before it even reaches the processing layer."
