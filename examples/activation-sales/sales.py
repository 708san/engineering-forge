def summarize(rows):
    """Return total yen and sorted held IDs; never guess conflicting amounts."""
    observations = {}
    for transaction, yen in rows:
        if not isinstance(transaction, str) or not transaction.strip():
            raise ValueError('nonempty transaction ID required')
        if type(yen) is not int or yen < 0:
            raise ValueError('nonnegative integer yen required')
        observations.setdefault(transaction, set()).add(yen)
    return (sum(next(iter(values)) for values in observations.values() if len(values) == 1),
            sorted(key for key, values in observations.items() if len(values) > 1))
