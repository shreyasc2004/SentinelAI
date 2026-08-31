# SentinelAI SDK

A production-grade error monitoring platform and Python SDK that automatically intercepts application crashes and uses AI to debug them in real-time. 

Unlike traditional error trackers that only show stack traces, SentinelAI acts as a "God-Mode" debugging assistant by capturing massive amounts of context and feeding it directly to large language models (like Llama 3 or Google Gemma) for instant root cause analysis.

## 🚀 Features (The 4 Pillars of Context)

When a crash occurs in your Python application, the Sentinel SDK automatically intercepts the `sys.excepthook` and captures:

1. **Raw Stack Trace:** The exact execution path leading to the crash.
2. **Local Variables:** A snapshot of all variables in memory at the exact moment of failure.
3. **Multi-File Source Code Context:** The SDK physically reads your file system, traversing the stack trace to extract the exact snippets of code from *every single file* involved in the crash.
4. **Log Trail (Pre-Crash):** A chronological buffer of the last 50 `logging` events that occurred in the milliseconds leading up to the failure.

The backend ingests this massive payload and feeds it to the AI, which generates a **Root Cause Explanation** and a **Suggested Code Fix** instantly on your dashboard.

## 📦 Installation

```bash
pip install sentinel-ai
```

## 🛠️ Quick Start

### 1. Get your API Key
1. Deploy this backend or go to your self-hosted dashboard.
2. Create an account and click **+ New Project**.
3. *(Optional)* Paste your Discord Webhook URL into the project settings to receive real-time ping alerts in your Discord server.
4. Copy the generated API Key.

### 2. Add it to your code
Place this at the very top of your main application file (e.g., `main.py`):

```python
from sdk import sentinel

# Initializes the tracker and intercepts all unhandled exceptions
sentinel.init(
    api_key="YOUR_PROJECT_API_KEY", 
    backend_url="https://your-backend-url.onrender.com" # Replace with your live URL
)
```

That's it! Sentinel runs completely invisibly in the background. If your application ever throws an unhandled exception, it will silently capture the 4 pillars of context and broadcast the AI analysis directly to your dashboard.

## 🖥️ Architecture
- **Backend:** FastAPI, SQLAlchemy, PostgreSQL, WebSockets
- **Frontend:** HTML5, Alpine.js, Tailwind CSS
- **AI Integration:** LangChain, OpenRouter (Llama 3, Gemma, Nemotron)
