import sys
import os

# Add the parent directory to sys.path so we can import our SDK
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sdk import sentinel
from billing import checkout_cart

# NOTE: Replace this with a real API key from your local dashboard
sentinel.init(api_key="c7cb5208-f847-4e1b-80aa-5a3e961254a9", backend_url="http://localhost:8000")

import logging
logging.basicConfig(level=logging.INFO)

def run_store():
    my_cart = [
        {"name": "Laptop", "price": 1200},
        {"name": "Mouse", "price": 50}
    ]
    logging.info("Main: Welcome to the store! Checking out...")
    checkout_cart(my_cart)

if __name__ == "__main__":
    run_store()
