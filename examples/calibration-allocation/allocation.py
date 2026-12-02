"""Small pure reservation function; no external effects."""
def reserve(inventory, requests):
    if not isinstance(inventory, dict):
        raise ValueError("invalid inventory")
    if any(not isinstance(k, str) or not k or type(v) is not int or v < 0
           for k, v in inventory.items()):
        raise ValueError("invalid inventory")
    if not isinstance(requests, (tuple, list)) or not requests:
        return False, inventory.copy()
    seen = set()
    for row in requests:
        if not isinstance(row, (tuple, list)) or len(row) != 2:
            return False, inventory.copy()
        name, quantity = row
        if (not isinstance(name, str) or name in seen or name not in inventory
                or type(quantity) is not int or quantity <= 0
                or quantity > inventory[name]):
            return False, inventory.copy()
        seen.add(name)
    remaining = inventory.copy()
    for name, quantity in requests:
        remaining[name] -= quantity
    return True, remaining
