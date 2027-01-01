import csv
import random
import tempfile
import unittest
from pathlib import Path

from rowfox.gate import gate, _scan
from rowfox.core import InvalidInput


class HistoryGate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.a, self.b = [Path(temp.name) / name for name in ('a.csv', 'b.csv')]

    @staticmethod
    def write(path, rows, style=csv.QUOTE_MINIMAL):
        with path.open('w', newline='', encoding='utf-8') as stream:
            writer = csv.writer(stream, quoting=style)
            writer.writerow(['id', 'label'])
            writer.writerows(rows)

    def compare(self):
        a = gate(self.a, self.b, 'id')
        b = gate(self.a, self.b, 'id', engine='python')
        used = a.pop('engine')
        b.pop('engine')
        self.assertEqual(a, b)
        return used

    def test_shuffled_quoted_exports(self):
        rng = random.Random(78)
        labels = ['東京', 'café', 'a,b', '""', 'a"b', 'ñ, "AB"', '', '  ', '001']
        for i in range(150):
            left = [(str(n), rng.choice(labels)) for n in range(60)]
            right = left[i % 5:] + [('added', 'ñ, "AB"')]
            right[3] = (right[3][0], 'changed')
            rng.shuffle(right)
            self.write(self.a, left)
            self.write(self.b, right, csv.QUOTE_ALL)
            engine = self.compare()
            if _scan:
                self.assertEqual(engine, 'native')

    def test_invalid_or_unsupported(self):
        self.write(self.a, [('a', 'ñ'), ('b', 'hello')])
        for rows in [[('b', 'é'), ('a', 'x'), ('b', 'other')], [(' ', 'é')]]:
            self.write(self.b, rows)
            with self.assertRaises(InvalidInput):
                gate(self.a, self.b, 'id')
        for rows in [[('a', 'one\ntwo')], [('東京', 'one')], [('a"b', '7')]]:
            self.write(self.b, rows)
            self.assertEqual(self.compare(), 'python')
