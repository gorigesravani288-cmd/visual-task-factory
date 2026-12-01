import shutil
import tempfile
import unittest

from vtf.mutate import run
from vtf.pipeline import build_dataset


class TestMutation(unittest.TestCase):
    def test_gate_catches_wrong_labels_and_edited_images(self):
        d = tempfile.mkdtemp()
        try:
            build_dataset(16, 11, d, quiet=True)
            res = run(d, limit=16)
            self.assertEqual(res["label_kill_rate_pct"], 100.0)
            self.assertGreater(res["image_mutants"], 5)
            self.assertEqual(res["image_kill_rate_pct"], 100.0)
            self.assertEqual(res["survivors"], [])
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
