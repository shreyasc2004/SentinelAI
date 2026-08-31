import logging

def finalize_transaction(transaction_data: dict):
    # This will crash because 'tax_rate' is missing from the dictionary
    logging.info("API: Calculating final total...")
    total = transaction_data['subtotal'] * (1 + transaction_data['tax_rate'])
    return total
