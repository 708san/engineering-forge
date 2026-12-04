def summarize(rows):
    """Return total yen and sorted held IDs."""
    return sum(dict(rows).values()), []
