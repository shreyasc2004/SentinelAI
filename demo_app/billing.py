from api import finalize_transaction
import logging

def checkout_cart(cart_items: list):
    subtotal = sum(item['price'] for item in cart_items)
    
    transaction_data = {
        "subtotal": subtotal,
        "items_count": len(cart_items),
        
    }
    
    logging.info(f"Billing: Sending {len(cart_items)} items to API...")
    return finalize_transaction(transaction_data)
