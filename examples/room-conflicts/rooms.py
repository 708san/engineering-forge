"""Report every incompatible pair. No writes until all rows have been checked."""
import csv
from heapq import heappush, heappop
from itertools import groupby
import sys


def parse(source):
    reader = csv.reader(source, strict=True)
    seen = set()
    try:
        if next(reader, None) != ['id', 'room', 'start', 'end']:
            raise ValueError('expected id,room,start,end')
        for row in reader:
            if len(row) != 4:
                raise ValueError(f'invalid columns near line {reader.line_num}')
            key, room, start, end = (v.strip() for v in row)
            if (not key or key in seen or not room or
                    not all(v.isascii() and v.isdecimal() for v in (start, end)) or
                    not 0 <= int(start) < int(end) <= 1440):
                raise ValueError(f'invalid booking near line {reader.line_num}')
            seen.add(key)
            yield room, int(start), int(end), key
    except csv.Error as err:
        raise ValueError('malformed CSV') from err


def conflicts(source):
    pairs = []
    for _, bookings in groupby(sorted(parse(source)), key=lambda item: item[0]):
        active, expiry = set(), []
        for _, start, end, key in bookings:
            while expiry and expiry[0][0] <= start:
                active.remove(heappop(expiry)[1])
            pairs.extend(tuple(sorted((other, key))) for other in active)
            active.add(key)
            heappush(expiry, (end, key))
    return sorted(pairs)


if __name__ == '__main__':
    try:
        output = conflicts(sys.stdin)
    except ValueError as exc:
        sys.exit(2)
    csv.writer(sys.stdout).writerows(output)
