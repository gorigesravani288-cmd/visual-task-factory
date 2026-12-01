import os
import shutil
import tempfile
import unittest

import numpy as np

from vtf.common import VerificationError, normalise_answer, sample_rng
from vtf.evaluate import evaluate, is_correct
from vtf.families import FAMILIES, try_once, verify_image
from vtf.pipeline import build_dataset, load_dataset, reverify
from vtf.render import bars as rb
from vtf.render import shapes as rs
from vtf.verify import bars as vb
from vtf.verify import shapes as vs


class TestDeterminism(unittest.TestCase):
    def test_same_seed_same_bytes(self):
        a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            build_dataset(12, 5, a, quiet=True)
            build_dataset(12, 5, b, quiet=True)
            ra, rb_ = load_dataset(a), load_dataset(b)
            self.assertEqual([r["image_sha256"] for r in ra], [r["image_sha256"] for r in rb_])
            self.assertEqual([r["answer"] for r in ra], [r["answer"] for r in rb_])
        finally:
            shutil.rmtree(a), shutil.rmtree(b)

    def test_prefix_stability(self):
        """Sample i must not depend on dataset size."""
        a, b = tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            build_dataset(6, 9, a, quiet=True)
            build_dataset(12, 9, b, quiet=True)
            self.assertEqual([r["image_sha256"] for r in load_dataset(a)],
                             [r["image_sha256"] for r in load_dataset(b)][:6])
        finally:
            shutil.rmtree(a), shutil.rmtree(b)


class TestVerifierAgreement(unittest.TestCase):
    """Verifier (pixels only) must reproduce the generator's answer for every template and level."""

    def test_every_template_every_level(self):
        for fam, spec in FAMILIES.items():
            for tmpl in spec["qa"].TEMPLATES:
                for level in ("easy", "medium", "hard"):
                    done = 0
                    for k in range(40):
                        rng = sample_rng(1000 + k, 0)
                        res, _ = try_once(fam, tmpl, level, rng)
                        if res is None:
                            continue
                        sc, q = res
                        img = spec["render"].render(sc, rng)
                        ans, m = verify_image(fam, img, sc, tmpl, q["params"])
                        self.assertEqual(str(ans), str(q["answer"]), (fam, tmpl, level))
                        if "values" in m and "threshold" in m:  # bars: full value recovery
                            self.assertEqual(m["values"], sc["values"], (tmpl, level))
                        if "series" in m:  # lines: every point recovered
                            self.assertEqual(m["series"], sc["series"], (tmpl, level))
                        if fam == "pies":
                            self.assertEqual(m["values"], sc["values"], (tmpl, level))
                        done += 1
                        if done >= 2:
                            break
                    self.assertGreaterEqual(done, 1, f"{tmpl}/{level} produced no valid sample")

    def test_shape_types_recovered(self):
        for k in range(15):
            rng = sample_rng(77, k)
            sc = rs.sample_scene(rng, "hard")
            m = vs.measure(rs.render(sc, rng))
            truth = sorted((o["color"], o["shape"], round(o["cx"]), round(o["cy"])) for o in sc["objects"])
            got = sorted((o["color"], o["shape"], round(o["cx"]), round(o["cy"])) for o in m["objects"])
            self.assertEqual(len(truth), len(got))
            for t, g in zip(truth, got):
                self.assertEqual(t[:2], g[:2])
                self.assertLessEqual(abs(t[2] - g[2]) + abs(t[3] - g[3]), 3)


class TestDemoDeterminism(unittest.TestCase):
    def test_sample_then_reveal_use_same_image(self):
        from vtf.demo.server import build
        for fam in ("any", "bars", "lines", "pies", "shapes"):
            a = build(fam, "any", 321)
            b = build(a["family"], a["level"], 321, a["template"])  # what /api/reveal does
            self.assertEqual(np.asarray(a["img"]).tobytes(), np.asarray(b["img"]).tobytes())
            self.assertEqual(a["q"]["text"], b["q"]["text"])


class TestNegativeControls(unittest.TestCase):
    def test_blank_image_rejected(self):
        blank = np.full((480, 640, 3), 255, np.uint8)
        with self.assertRaises(VerificationError):
            vs.measure(blank)
        with self.assertRaises(VerificationError):
            vb.measure(blank, ["a", "b", "c"], 10)

    def test_corrupted_image_changes_answer_or_fails(self):
        rng = sample_rng(3, 0)
        sc = rb.sample_scene(rng, "medium")
        img = np.asarray(rb.render(sc, rng)).copy()
        m0 = vb.measure(img, sc["categories"], sc["tick_step"])
        # erase the tallest bar's top half -> its measured value must drop
        i = int(np.argmax(sc["values"]))
        m_cols = np.where((img.max(2) - img.min(2) > 60).sum(0) >= 8)[0]
        runs = np.split(m_cols, np.where(np.diff(m_cols) > 1)[0] + 1)
        a, b = runs[i][0], runs[i][-1]
        top = int(rb.PLOT_B - sc["values"][i] * sc["ppu"])
        img[top:top + int(sc["values"][i] * sc["ppu"] // 2), a:b + 1] = 255
        m1 = vb.measure(img, sc["categories"], sc["tick_step"])
        self.assertLess(m1["values"][i], m0["values"][i])


class TestDatasetQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp()
        build_dataset(54, 21, cls.dir, quiet=True)
        cls.recs = load_dataset(cls.dir)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def test_all_verified_and_audit_clean(self):
        self.assertEqual(len(self.recs), 54)
        res = reverify(self.dir)
        self.assertEqual(res["failed"], 0)

    def test_no_duplicates_and_margins(self):
        self.assertEqual(len({r["image_sha256"] for r in self.recs}), len(self.recs))
        for r in self.recs:
            self.assertGreaterEqual(r["margin_px"], 5.0)

    def test_all_templates_covered(self):
        want = sum(len(s["qa"].TEMPLATES) for s in FAMILIES.values())
        self.assertEqual(len({r["template"] for r in self.recs}), want)

    def test_oracle_perfect_random_low(self):
        self.assertEqual(evaluate(self.dir, "oracle")["all"]["accuracy"], 1.0)
        self.assertLess(evaluate(self.dir, "random")["all"]["accuracy"], 0.5)


class TestAnswerMatching(unittest.TestCase):
    def test_normalisation(self):
        rec = dict(answer="3", answer_type="number", options=[])
        self.assertTrue(is_correct(rec, "There are three shapes."))
        self.assertTrue(is_correct(rec, "3."))
        rec = dict(answer="yes", answer_type="yes_no", options=["yes", "no"])
        self.assertTrue(is_correct(rec, "Yes, it is."))
        self.assertFalse(is_correct(rec, "No"))
        rec = dict(answer="Mar", answer_type="category", options=["Jan", "Mar", "Apr"])
        self.assertTrue(is_correct(rec, "The answer is Mar."))
        self.assertEqual(normalise_answer("**blue circle**"), "blue circle")


if __name__ == "__main__":
    unittest.main()
