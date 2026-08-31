import urllib.request
import urllib.error
import json

payload = {
    "error_type": "KeyError",
    "error_message": "test",
    "stack_trace": "test",
    "context_locals": "test",
    "source_code_context": "test",
    "recent_logs": "test"
}

req = urllib.request.Request(
    'http://localhost:8000/api/ingest',
    data=json.dumps(payload).encode('utf-8'),
    headers={
        'Content-Type': 'application/json',
        'x-api-key': 'YOUR_PROJECT_API_KEY'
    },
    method='POST'
)

try:
    urllib.request.urlopen(req)
    print("SUCCESS!")
except urllib.error.HTTPError as e:
    print('ERROR STATUS:', e.code)
    print('ERROR BODY:', e.read().decode('utf-8'))
except Exception as e:
    print('OTHER ERROR:', str(e))
