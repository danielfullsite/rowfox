import subprocess
import sys
import unittest

class MigrationTests(unittest.TestCase):
    def test_command_aliases(self):
        def demo(name):
            return subprocess.run([sys.executable, "-m", name, "demo"],
                                  capture_output=True, check=True).stdout
        current = demo("rowfox")
        self.assertIn(b"Rowfox",current)
        self.assertEqual(current, demo("reportrift"))

    def test_same_engine(self):
        from rowfox.core import replay_receipt
        from reportrift.core import replay_receipt as legacy
        self.assertIs(legacy, replay_receipt)
