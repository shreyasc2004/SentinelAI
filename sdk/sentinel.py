import sys
import traceback
import json
import threading
import urllib.request
import urllib.error
import urllib.parse
import logging
from collections import deque

class SentinelLogHandler(logging.Handler):
    def __init__(self, maxlen=50):
        super().__init__()
        self.log_buffer = deque(maxlen=maxlen)
        self.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))

    def emit(self, record):
        try:
            msg = self.format(record)
            self.log_buffer.append(msg)
        except Exception:
            self.handleError(record)

class Sentinel:
    def __init__(self, api_key: str, backend_url: str = "http://localhost:8000"):
        self.api_key = api_key
        self.backend_url = backend_url.rstrip("/")
        self._original_excepthook = sys.excepthook
        sys.excepthook = self._custom_excepthook
        
        # Attach our custom log handler to the root logger
        self.log_handler = SentinelLogHandler(maxlen=50)
        root_logger = logging.getLogger()
        root_logger.addHandler(self.log_handler)
        if root_logger.getEffectiveLevel() > logging.INFO:
            root_logger.setLevel(logging.INFO)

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
            
            # 1. Extract locals from the innermost traceback frame
            locals_dict = {}
            tb = exc_traceback
            
            # Keep track of all unique files and line numbers in the traceback
            traceback_files = set()
            
            while tb:
                # Add file to our set for source code extraction
                filename = tb.tb_frame.f_code.co_filename
                lineno = tb.tb_lineno
                
                # Exclude python standard library and site-packages to only get the developer's code
                if "site-packages" not in filename and "Python" not in filename and filename.startswith("/" if sys.platform != "win32" else "C:"):
                    traceback_files.add((filename, lineno))

                if not tb.tb_next: # We are at the innermost frame
                    break
                tb = tb.tb_next
            
            # Only serialize basic types for locals
            for k, v in tb.tb_frame.f_locals.items():
                if isinstance(v, (int, float, str, bool, type(None))):
                    locals_dict[k] = v
                else:
                    locals_dict[k] = f"<{type(v).__name__}>"

            # 2. Extract multi-file source code context
            source_code_context = ""
            import os
            for filename, lineno in list(traceback_files):
                try:
                    if os.path.exists(filename):
                        with open(filename, "r", encoding="utf-8") as f:
                            lines = f.readlines()
                            start_line = max(0, lineno - 10)
                            end_line = min(len(lines), lineno + 10)
                            snippet = "".join(lines[start_line:end_line])
                            source_code_context += f"--- {filename} (Around Line {lineno}) ---\n{snippet}\n\n"
                except Exception:
                    pass

            # 3. Extract API / Network Context if the exception is HTTP related
            if hasattr(exc_value, "response") and exc_value.response is not None:
                try:
                    status_code = getattr(exc_value.response, "status_code", "Unknown Status")
                    url = getattr(exc_value.response, "url", getattr(exc_value.request, "url", "Unknown URL"))
                    source_code_context = f"--- API FAILURE CONTEXT ---\nFailed Request URL: {url}\nStatus Code: {status_code}\n\n" + source_code_context
                except Exception:
                    pass

            # 4. Extract Log Trail
            recent_logs = "\n".join(self.log_handler.log_buffer)

            payload = {
                "error_type": error_type,
                "error_message": error_message,
                "stack_trace": stack_trace,
                "context_locals": json.dumps(locals_dict, indent=2),
                "source_code_context": source_code_context,
                "recent_logs": recent_logs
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
            
            print(f"--- SDK DEBUG: SENDING TO {self.backend_url}/api/ingest WITH API KEY: '{self.api_key}' ---")
            
            with urllib.request.urlopen(req, timeout=5) as response:
                pass # Successfully sent
                
        except Exception as e:
            # Silently fail, it's an error tracker, we shouldn't crash the host app more
            print(f"--- SENTINEL SDK INTERNAL ERROR: {e} ---")
            traceback.print_exc()
            pass

def init(api_key: str, backend_url: str = "http://localhost:8000"):
    """Initialize the SentinelAI SDK."""
    Sentinel(api_key=api_key, backend_url=backend_url)
