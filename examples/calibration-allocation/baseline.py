"""Deliberately deficient initial implementation, for public calibration only."""
def reserve(inventory, requests):
    remaining = inventory.copy()
    for name, quantity in requests:
        if name not in remaining or remaining[name] < quantity:
            return False, remaining
        remaining[name] -= quantity
    return True, remaining
