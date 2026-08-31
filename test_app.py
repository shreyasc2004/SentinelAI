import sys
from sdk import sentinel

# Initialize the tracker with a dummy API key (we will replace this with a real one after creating a project)
# NOTE: Replace 'YOUR_API_KEY_HERE' with a real API key from the dashboard
sentinel.init(api_key="c6e96dc8-ce36-44b9-8a2b-517f22a93c92", backend_url="http://localhost:8000")

def process_payment(user_id: int):
    # This dictionary simulates a database lookup
    user_cart = {
        "item_name": "MacBook Pro",
        "price": 1200
    }
    
    # This will trigger a KeyError because 'discount_code' doesn't exist in the dictionary!
    discount = user_cart["discount_code"]
    
    return user_cart["price"] - discount

def process_data():
    items_processed = 42
    print(f"Processing {items_processed} items...")
    
    # This will trigger a KeyError
    result = process_payment(105)
    print("Result:", result)

if __name__ == "__main__":
    print("Starting vulnerable application...")
    process_data()
