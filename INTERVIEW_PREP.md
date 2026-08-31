# SentinelAI - Complete Interview Preparation Guide

*You requested everything in one shot. This is your comprehensive, end-to-end study guide for SentinelAI. Read this top-to-bottom before your interview.*

---

## CHAPTER 1 — PROJECT OVERVIEW

### What did we build?
We built **SentinelAI**, an automated application monitoring platform consisting of a lightweight Python SDK and a full-stack cloud dashboard.

### What problem does it solve?
Traditional stack traces tell you *where* code broke, but not *why* it broke, because the actual data (variables) present at the time of the crash are lost. SentinelAI solves this by capturing the **actual local variable values** from memory at the exact moment of the crash and using an AI to instantly explain the root cause and provide a code fix.

### Who would use it?
Software engineers and DevOps teams maintaining production Python applications.

### The Main User Journey
1. A developer creates an account on SentinelAI and gets a UUID API Key.
2. They add 2 lines of code to initialize the SDK in their Python app.
3. A user does something unexpected, causing a crash.
4. The developer gets an instant Discord ping. 
5. They open the dashboard, read the AI's explanation, copy the suggested fix, and patch the bug.

---

## CHAPTER 2 — ARCHITECTURE

### Actual Architecture of SentinelAI

```text
[Client Application]
       ↓ (1. Unhandled Exception)
[SentinelAI Python SDK]
       ↓ (2. HTTP POST JSON Payload)
[FastAPI Backend /ingest]
       ↓ (3. Save to DB, Trigger Background Task)
[PostgreSQL Database] 
       ↓ (4. Async LLM Request)
[OpenRouter API (Nemotron-120b)]
       ↓ (5. Broadcast Analysis)
[WebSocket Manager]
       ↓ (6. Live Push)
[Alpine.js Frontend UI]
```

### Component Breakdown
* **Client SDK**: Hooks into Python's `sys.excepthook`. Extracts memory variables. Spawns a background thread to send data to the backend without freezing the dying application.
* **FastAPI Backend**: The core routing engine. Handles auth, REST endpoints, and WebSockets.
* **PostgreSQL**: Stores Users, Projects, and ErrorEvents.
* **Background Tasks**: FastAPI's `BackgroundTasks` processes the LLM request so the `/ingest` API returns a `200 OK` instantly, rather than making the SDK wait 5 seconds for the AI to finish.
* **Alpine.js Frontend**: A lightweight, reactive frontend that holds state and updates the UI instantly when a WebSocket message arrives.

---

## CHAPTER 3 — COMPLETE END-TO-END FLOW (The Crash Cycle)

If they ask you to draw the architecture, trace this exact path:

### Step 1: The Crash (SDK)
* A variable triggers a `KeyError` in the client's app.
* Python's default behavior is interrupted by `sys.excepthook` which we overrode.
* The SDK (`sdk/sentinel.py`) traverses the traceback frames, extracts `locals()`, and formats a JSON payload.
* It spins up a `threading.Thread` to send an HTTP POST to `/api/ingest`.

### Step 2: The Ingestion (Backend)
* The FastAPI route `@app.post("/api/ingest")` receives the payload.
* It extracts the `x-api-key` header and queries the database to find the associated `Project`.
* It inserts a new `ErrorEvent` into PostgreSQL with status `unresolved`.
* It adds `process_error_background` to FastAPI's background tasks and returns `{"status": "logged"}` immediately.

### Step 3: Background Processing (Business Logic)
* `process_error_background` wakes up.
* It formats a prompt containing the error message and the extracted variables, and sends it to OpenRouter (LangChain).
* The LLM returns a markdown-formatted explanation and fix.
* The task updates the `ErrorEvent` row in the database with the AI analysis.

### Step 4: Webhook & WebSockets (Real-time Push)
* The background task checks if the project has a `discord_webhook_url`. If so, it fires a POST request to Discord.
* It uses the `ConnectionManager` to broadcast a WebSocket message: `{"type": "ai_analysis_complete"}` to the specific `api_key` channel.

### Step 5: Frontend Update
* The Alpine.js frontend receives the WebSocket message.
* It triggers an AJAX `fetch()` to `/api/errors` to pull the latest data.
* The UI updates dynamically without the user refreshing the page.

---

## CHAPTER 4 — SUCCESS & FAILURE FLOWS

### What if the Database fails?
* **Ingestion Flow**: The backend throws a 500 error. The SDK catches the timeout/500, prints a silent warning to the client's console, and allows the program to crash normally. *The client's app is never broken by our tracker failing.*

### What if the LLM timeouts?
* **Background Task**: The background task fails. The error is still saved in the database (Step 2 succeeded), but the `ai_explanation` field remains empty. The user still gets the raw error data on the dashboard, just without the AI text.

### What if the user inputs an invalid API Key?
* **Ingestion**: The backend returns a `401 Unauthorized`. The SDK silently fails and the crash is not logged.

---

## CHAPTER 5 — TECHNOLOGY STACK & "WHY"

### 1. Python & FastAPI
* **Why**: High performance (built on Starlette/Pydantic), native async support (crucial for WebSockets and LLM calls), and automatic OpenAPI docs.
* **Alternative**: Django. (Too heavy for a microservice-style API focused on WebSockets).

### 2. PostgreSQL & SQLAlchemy
* **Why**: Relational structure perfectly maps to `Users -> Projects -> Errors`. SQLAlchemy 2.0 provides robust ORM capabilities preventing SQL injection.
* **Alternative**: MongoDB. (Not chosen because the data is highly structured with strict foreign key constraints).

### 3. Alpine.js & TailwindCSS
* **Why**: Alpine.js provides React-like reactivity (state management, `x-for`, `x-if`) directly in HTML without needing a Node.js build step (Webpack/Vite). Tailwind allows rapid styling.
* **Alternative**: React. (Overkill for a two-page dashboard; Alpine keeps the repository lightweight and simple).

### 4. WebSockets
* **Why**: Polling the server every 5 seconds for new errors wastes bandwidth and database queries. WebSockets allow the server to actively *push* data to the client exactly when needed.

### 5. OpenRouter (Nemotron-120b)
* **Why**: OpenRouter is a unified API for LLMs. Nemotron-120b is highly capable of code reasoning.

---

## CHAPTER 6 — CODEBASE DEEP DIVE (Crucial Files)

### `main.py`
* **Purpose**: The brain of the backend.
* **Contains**: FastAPI app initialization, WebSocket `ConnectionManager`, Authentication routes (`/login`, `/register`), CRUD routes for Projects, and the `/ingest` route.
* **Important Function**: `process_error_background()`. This handles the LLM call and Discord webhook outside of the main request-response cycle.

### `sdk/sentinel.py`
* **Purpose**: The client-side payload generator.
* **Contains**: `init()` which overrides `sys.excepthook`. `_handle_exception()` which walks the traceback.
* **Important Detail**: It actively filters out un-serializable objects (like open file handles or active sockets) from `locals()` before converting them to JSON.

### `models.py`
* **Purpose**: SQLAlchemy database schemas.
* **Defines**: `User`, `Project`, and `ErrorEvent`. Notice that `ErrorEvent` has a foreign key to `Project.id`.

### `static/index.html`
* **Purpose**: The dashboard UI.
* **Contains**: Alpine.js state (`x-data="errorDashboard()"`), which manages `jwtToken`, `errors[]`, and the WebSocket listener.

---

## CHAPTER 7 — DATABASE DEEP DIVE

We use a SQL Relational model. 

1. **Users Table**: `id` (UUID), `email`, `hashed_password`.
2. **Projects Table**: `id`, `user_id` (FK), `name`, `api_key` (UUID), `discord_webhook_url`.
3. **Errors Table**: `id`, `project_id` (FK), `error_type`, `stack_trace`, `context_locals`, `ai_explanation`, `status`.

*Note: The `api_key` in the Projects table acts as the public identifier for the SDK to use, keeping the actual `project_id` private.*

---

## CHAPTER 8 — AUTHENTICATION & SECURITY

### How does Login work?
1. User submits email/password to `/api/auth/login`.
2. Backend hashes the password using `bcrypt` (via `passlib`) and compares it to the database.
3. Backend generates a JSON Web Token (JWT) signed with a secret key (`HS256` algorithm).
4. Frontend receives the JWT and stores it in `localStorage`.
5. For all future requests (e.g., getting projects), the frontend attaches `Authorization: Bearer <token>` to the HTTP headers.
6. The backend reads the token, verifies the signature, extracts the user's email, and fetches the `current_user` object.

### Multi-tenancy Isolation
If User A tries to view User B's errors, the backend intercepts it. In `@app.get("/api/errors")`, the query explicitly forces: 
`db.query(ErrorEvent).join(Project).filter(Project.user_id == current_user.id)`
*You literally cannot query an error that doesn't belong to a project you own.*

---

## CHAPTER 9 — DIFFICULTIES & TECHNICAL CHALLENGES

**Challenge 1: The SDK Blocking the Application**
* **Problem**: If the SDK made a normal synchronous HTTP request, and the SentinelAI server was slow (e.g. taking 2 seconds), the client's application would freeze for 2 seconds while crashing, resulting in terrible UX.
* **Solution**: I used Python's `threading.Thread(target=send_error).start()`. This fires the HTTP request in the background and allows the main program thread to exit immediately.

**Challenge 2: Un-serializable Memory Variables**
* **Problem**: When extracting `locals()`, variables might contain complex objects (like Database Connections or Thread Locks) that cannot be converted to JSON, causing the SDK to crash.
* **Solution**: I implemented a safe serialization helper that checks if an object is a basic type (`int`, `str`, `dict`, `list`). If it's a complex object, it safely converts it to a string representation (`<DatabaseConnection object>`) instead of attempting to parse it.

---

## CHAPTER 10 — SCALABILITY (The "1 Million Users" Question)

*If the interviewer asks: "How does this scale when 10,000 developers are using it?"*

### Level 1: Current Architecture (10 - 100 users)
* Currently using FastAPI `BackgroundTasks`. 
* **Bottleneck**: Background tasks run in the exact same memory space as the web server. If 1,000 errors come in at once, 1,000 LLM calls will execute simultaneously, maxing out the server's RAM and CPU, causing the API to crash.

### Level 2: Separation of Concerns (1,000 - 10,000 users)
* **Improvement**: I would introduce **Celery** (a distributed task queue) and **Redis** (a message broker).
* The FastAPI server would ONLY receive the error and push a message to Redis. 
* A separate pool of "Worker Servers" would pull from Redis and make the heavy LLM API calls. This decouples API ingestion (needs to be fast) from AI processing (inherently slow).

### Level 3: Database & SDK Optimization (100,000+ users)
* **Improvement**: Introduce **Rate Limiting** on the `/ingest` route so a misconfigured infinite loop in a client's code doesn't DDoS our database.
* **Improvement**: Introduce **Connection Pooling** (PgBouncer) for PostgreSQL.
* **Improvement**: Implement **Error Grouping/Deduplication**. Right now, if the same error happens 1,000 times, we make 1,000 database rows and 1,000 LLM calls. In production, we would hash the stack trace, check if we've seen it before, and if so, simply increment an `occurrences` counter instead of calling the AI again.

---

## CHAPTER 11 — CODE REVIEW & LIMITATIONS (Be honest!)

Interviewers respect engineers who know their code's flaws. If asked what you would improve:

1. **Missing Deduplication**: As mentioned above, the system currently treats identical errors as unique events. This is inefficient and expensive for LLM API costs.
2. **Missing SDK Fallbacks**: If the internet goes down on the client's machine during a crash, the error is lost forever. A true production SDK (like Sentry) writes the payload to a local temporary file and retries sending it when the app restarts.
3. **Pagination**: The `/api/errors` endpoint returns *all* errors. If a project has 50,000 errors, the JSON payload will be massive and crash the browser. We need to implement SQLAlchemy `limit()` and `offset()`.

---

## CHAPTER 12 — INTERVIEW QUESTION BANK

### Q1: Why did you use WebSockets instead of Long Polling?
**Answer**: "Because error monitoring is highly event-driven. Polling the server every 3 seconds means 99% of requests return empty, wasting server resources and database reads. WebSockets keep a persistent TCP connection open, allowing the server to push the exact payload immediately only when an event occurs, which is much more efficient at scale."

### Q2: How does the SDK know which project an error belongs to?
**Answer**: "When the developer calls `sentinel.init(api_key='...')`, the SDK stores the API key in memory. When a crash happens, it includes that key in the HTTP headers (`x-api-key`). The FastAPI backend reads the header, looks up the key in the PostgreSQL `Projects` table, and associates the new error with that Project's ID."

### Q3: What happens if the LLM API (OpenRouter) goes down?
**Answer**: "Because I decoupled the ingestion from the processing using `BackgroundTasks`, the client's application is unaffected, and the error is successfully saved to our database. The only side effect is that the `ai_explanation` field will be empty. I wrap the LLM call in a `try/except` block to ensure a timeout doesn't crash the worker thread."

### Q4: Why didn't you use React/Next.js for the frontend?
**Answer**: "I wanted to keep the architecture lightweight. React requires a Node.js build process and complex state management. Since the dashboard is essentially just two views (Login and Dashboard) with a WebSocket listener, Alpine.js allowed me to inject reactivity directly into plain HTML templates, drastically reducing the complexity and deployment overhead."

---

## FINAL REVISION SHEET (Memorize this for the whiteboard)

* **Backend**: Python, FastAPI, SQLAlchemy
* **Database**: PostgreSQL (Relational, ACID compliant)
* **Frontend**: HTML, TailwindCSS, Alpine.js
* **SDK**: Native Python `sys.excepthook` + `threading`
* **Real-time**: FastAPI WebSockets
* **Auth**: JWT (JSON Web Tokens) with bcrypt password hashing
* **AI**: LangChain + OpenRouter (Nemotron-120b)
* **Deployment**: Render (Infrastructure as Code via `render.yaml`)

**Your ultimate defense:**
"I built SentinelAI because traditional stack traces lack the runtime context needed to solve bugs quickly. By extracting memory variables natively and passing them through an LLM asynchronously, I automated the most tedious part of software engineering. I chose FastAPI for its native async support which made WebSockets and LLM calls trivial, and deployed it on Render for scalable, hands-off infrastructure."
