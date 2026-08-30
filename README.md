# SentinelAI SDK

A Python SDK that automatically catches unhandled exceptions in your production applications and uses AI to suggest code fixes in real-time.

## How It Works
When your application crashes, the SDK intercepts the crash, extracts the stack trace and the local variables, and sends them to the SentinelAI backend. The backend uses an LLM to analyze the crash context, generating an explanation and a suggested fix, which is instantly broadcasted to your dashboard and Discord.

## Installation

Install the SDK directly via pip:
```bash
pip install sentinel-ai
```

## Quick Start

### 1. Get your API Key
1. Go to the [SentinelAI Dashboard](https://sentinel-ai-backend-39po.onrender.com).
2. Create an account and click **+ New Project**.
3. *(Optional)* Paste your Discord Webhook URL into the project settings to receive real-time ping alerts in your Discord server when an error occurs.
4. Copy the generated API Key.

### 2. Add it to your code
Place this at the very top of your main application file:

```python
from sdk import sentinel

# Initializes the tracker and intercepts all unhandled exceptions
sentinel.init(
    api_key="YOUR_PROJECT_API_KEY", 
    backend_url="https://sentinel-ai-backend-39po.onrender.com"
)
```

That's it! Whenever your application crashes, the error and AI analysis will instantly appear on your dashboard.
