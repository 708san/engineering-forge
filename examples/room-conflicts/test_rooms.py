import csv
import io
from itertools import combinations
import random
import subprocess
import sys
import unittest

from rooms import conflicts


def data(rows):
    f = io.StringIO()
    csv.writer(f).writerows([['id', 'room', 'start', 'end'], *rows])
    f.seek(0)
    return f


def reference(rows, cleanup=0):
    return sorted(tuple(sorted([a[0], b[0]])) for a, b in combinations(rows, 2)
                  if a[1] == b[1] and max(a[2], b[2]) < min(a[3], b[3]) + cleanup)


class Contract(unittest.TestCase):
    def test_nested_and_touching(self):
        rows = [('z', '1', 0, 60), ('b', '1', 15, 30), ('a', '1', 30, 60),
                ('c', '1', 30, 60), ('x', '2', 20, 50)]
        self.assertEqual(conflicts(data(rows)), [('a','c'),('a','z'),('b','z'),('c','z')])

    def test_invalid(self):
        for row in [('a','x',4,5), ('b',' ',2,3), ('b','x',1,1), ('b','x',4,3),
                    ('b','x',-1,1), ('b','x',0,1441), ('b','x',1), ('b','x',0,1.5)]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                conflicts(data([('a','x',0,10), row]))

    def test_csv(self):
        self.assertEqual(conflicts(data([('b,b','会議室',0,1440),('a','会議室',0,1)])),
                         [('a','b,b')])
        for raw in ['', 'room,id,start,end\n', 'id,room,start,end\n"bad']:
            with self.assertRaises(ValueError):
                conflicts(io.StringIO(raw))

    def test_invalid_tail_never_emits_partial_results(self):
        f = data([('a','1',1,4), ('b','1',2,3), ('a','1',4,5)])
        result = subprocess.run([sys.executable, '-B', 'rooms.py'], input=f.read(),
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')

    def test_against_pairs(self):
        rng = random.Random(114)
        for n in range(51):
            rows = []
            for i in range(n):
                start = rng.randrange(100)
                rows.append((str(i), str(rng.randrange(3)), start, start+rng.randrange(1,36)))
            expected = reference(rows)
            rng.shuffle(rows)
            self.assertEqual(conflicts(data(rows)), expected)
            for cleanup in (0, 1, 15, 120):
                self.assertEqual(conflicts(data(rows), cleanup), reference(rows, cleanup))

    def test_cleanup_boundary_and_room_isolation(self):
        rows = [('a', 'x', 0, 60), ('b', 'x', 64, 65), ('c', 'x', 65, 66),
                ('d', 'y', 63, 67)]
        self.assertEqual(conflicts(data(rows), 5), [('a','b'), ('b','c')])
        self.assertEqual(conflicts(data(rows), 0), conflicts(data(rows)))

    def test_invalid_cleanup(self):
        for value in (-1, True, 2.5):
            with self.assertRaises(ValueError):
                conflicts(data([]), value)

    def test_cli_cleanup(self):
        f = data([('a','1',1,4), ('b','1',4,5)])
        result = subprocess.run([sys.executable, '-B', 'rooms.py', '--cleanup', '2'],
                                input=f.read(), capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), 'a,b')
