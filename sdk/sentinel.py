import sys
import traceback
import json
import threading
import urllib.request
import urllib.error
import urllib.parse

class Sentinel:
    def __init__(self, api_key: str, backend_url: str = "http://localhost:8000"):
        self.api_key = api_key
        self.backend_url = backend_url
        self._original_excepthook = sys.excepthook
        sys.excepthook = self._custom_excepthook

    def _custom_excepthook(self, exc_type, exc_value, exc_traceback):
        # 1. Send error to backend async so we don't block the crash dump
        thread = threading.Thread(target=self._send_error_to_backend, args=(exc_type, exc_value, exc_traceback))
        thread.start()
        
        # 2. Call the original hook to print to console as usual
        self._original_excepthook(exc_type, exc_value, exc_traceback)
        
        # 3. Wait for the background thread to finish before exiting
        thread.join(timeout=2.0)

    def _send_error_to_backend(self, exc_type, exc_value, exc_traceback):
        try:
            # Extract basic info
            error_type = exc_type.__name__
            error_message = str(exc_value)
            
            # Extract stack trace
            tb_lines = traceback.format_exception(exc_type, exc_value, exc_traceback)
            stack_trace = "".join(tb_lines)
            
            # Extract locals from the innermost traceback frame
            locals_dict = {}
            tb = exc_traceback
            while tb.tb_next:
                tb = tb.tb_next
            
            # Only serialize basic types to avoid recursion/JSON errors
            for k, v in tb.tb_frame.f_locals.items():
                if isinstance(v, (int, float, str, bool, type(None))):
                    locals_dict[k] = v
                else:
                    locals_dict[k] = f"<{type(v).__name__}>"

            payload = {
                "error_type": error_type,
                "error_message": error_message,
                "stack_trace": stack_trace,
                "context_locals": json.dumps(locals_dict, indent=2)
            }

            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                f"{self.backend_url}/api/ingest",
                data=data,
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": self.api_key
                },
                method="POST"
            )
            
            with urllib.request.urlopen(req, timeout=5) as response:
                pass # Successfully sent
                
        except Exception as e:
            # Silently fail, it's an error tracker, we shouldn't crash the host app more
            pass

def init(api_key: str, backend_url: str = "http://localhost:8000"):
    """Initialize the SentinelAI SDK."""
    Sentinel(api_key=api_key, backend_url=backend_url)
