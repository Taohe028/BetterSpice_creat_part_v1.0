from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import fastpath  # noqa: E402
from units import normalize_value, parse_interval, parse_quantity  # noqa: E402


def load_fixture(name: str) -> dict:
    return json.loads((ROOT / "tests" / "fixtures" / name).read_text(encoding="utf-8"))


class UnitParserTests(unittest.TestCase):
    def test_quantity_examples(self):
        self.assertEqual(parse_quantity("14mΩ"), (0.014, "Ohm"))
        self.assertEqual(parse_quantity("110mV"), (0.11, "V"))
        self.assertEqual(parse_quantity("10ms"), (0.01, "s"))
        self.assertEqual(parse_quantity("1.2 A²s"), (1.2, "A2s"))
        self.assertEqual(parse_quantity("32V"), (32.0, "V"))
        self.assertAlmostEqual(parse_quantity("720Ω")[0], 720.0)

    def test_intervals(self):
        self.assertEqual(parse_interval("-55°C ~ 125°C"), (-55.0, 125.0, "C"))
        self.assertEqual(parse_interval("−40℃～+85℃"), (-40.0, 85.0, "C"))
        self.assertEqual(parse_interval("-55 ~ 125°C"), (-55.0, 125.0, "C"))
        self.assertIsNone(parse_interval("14mΩ"))

    def test_unknown_unit_is_an_error(self):
        with self.assertRaises(ValueError):
            parse_quantity("42furlongs")

    def test_normalize_value(self):
        self.assertEqual(
            normalize_value("14mΩ"),
            {"input": "14mΩ", "kind": "quantity", "value": 0.014, "unit": "Ohm"},
        )


class SanityTests(unittest.TestCase):
    def test_relay_fixture_is_sane(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        result = fastpath.sanity_check(bspart)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["relay_variant"], "spst_no")
        self.assertAlmostEqual(result["relay_p_coil_check"]["p_coil"], 0.2)
        self.assertAlmostEqual(result["relay_p_coil_check"]["v2_over_r"], 0.2)
        expected = fastpath.expected_model_p(bspart)
        self.assertEqual(expected["vcoil"], 12)
        self.assertEqual(expected["rcoil"], 720)
        self.assertEqual(expected["vpick"], 9)
        self.assertEqual(expected["t_op"], 0.01)
        self.assertEqual(expected["diode"], 0)

    def test_wrong_unit_and_column(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        bad = copy.deepcopy(bspart)
        bad["electrical"]["r_coil"]["unit"] = "V"
        bad["electrical"]["r_coil"]["typ"] = 720
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("unit" in e for e in result["errors"]))

        bad = copy.deepcopy(bspart)
        bad["electrical"]["v_dropout"]["min"] = 20
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("v_dropout" in e for e in result["errors"]))

    def test_relay_pin_and_variant_checks(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        bad = copy.deepcopy(bspart)
        bad["identity"]["variant"] = "spdt"
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("variant spdt" in e for e in result["errors"]))

        bad = copy.deepcopy(bspart)
        bad["package"]["pins"][1]["function"] = "coil-"
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("U+2212" in e for e in result["errors"]))

    def test_missing_required_coil_values(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        bad = copy.deepcopy(bspart)
        del bad["electrical"]["r_coil"]
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("r_coil" in e for e in result["errors"]))

    def test_power_consistency(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        bad = copy.deepcopy(bspart)
        bad["electrical"]["p_coil"]["typ"] = 4.5
        result = fastpath.sanity_check(bad)
        self.assertFalse(result["ok"])
        self.assertTrue(any("p_coil" in e for e in result["errors"]))


class RiskTests(unittest.TestCase):
    def test_snippet_fuse_is_high_risk(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        bspart["kind"] = "protection.fuse"
        # Keep the relay pins out of this test; risk classification does not inspect them.
        r = fastpath.classify_risk(bspart, "search_snippet", {"warnings": []})
        self.assertEqual(r["level"], "high")
        self.assertTrue(r["requires_quick_review"])
        self.assertIn("high_risk_kind", r["flags"])
        self.assertIn("source_search_snippet", r["flags"])

    def test_unknown_source_flags_review(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        r = fastpath.classify_risk(bspart, "unknown", {"warnings": []})
        self.assertEqual(r["level"], "high")
        self.assertTrue(r["requires_quick_review"])

    def test_derived_values_are_recorded_but_not_blocking(self):
        bspart = load_fixture("jzc-11fh-012-1h1l.bspart")
        r = fastpath.classify_risk(bspart, "page", {"warnings": []})
        self.assertIn("derived_values_present", r["flags"])
        self.assertIn("v_pickup", r["derived_fields"])
        self.assertIn("v_dropout", r["derived_fields"])


class CopyTests(unittest.TestCase):
    def test_copy_checked_is_idempotent_and_safe(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td) / "src"
            dst = Path(td) / "dst"
            src.write_text("a", encoding="utf-8")
            self.assertEqual(fastpath._copy_checked(src, dst, False)["action"], "copied")
            self.assertEqual(fastpath._copy_checked(src, dst, False)["action"], "already_same")
            dst.write_text("b", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                fastpath._copy_checked(src, dst, False)
            self.assertEqual(fastpath._copy_checked(src, dst, True)["action"], "overwritten")
            self.assertEqual(dst.read_text(encoding="utf-8"), "a")


class BuildTests(unittest.TestCase):
    @unittest.skipUnless(fastpath.BSPICE.exists(), "BetterSPICE is not installed on this machine")
    def test_build_fuse_fixture_from_spec(self):
        spec = ROOT / "tests" / "fixtures" / "jfc0603-1500fs.spec.json"
        with tempfile.TemporaryDirectory() as td:
            out = Path(td) / "JFC0603-1500FS.bspart"
            report = fastpath.build_bspart_from_spec(spec, out, budget_s=60)
            self.assertTrue(report["ok"], report)
            self.assertTrue(out.exists())
            self.assertEqual(report["validate"]["errors"], 0)
            self.assertEqual(report["validate"]["warnings"], 0)
            self.assertTrue(report["within_budget"])
            self.assertIn("high_risk_kind", report["risk"]["flags"])
            self.assertIn("source_search_snippet", report["risk"]["flags"])
            self.assertTrue(report["risk"]["requires_quick_review"])
            built = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(built["provenance"]["source"]["level"], "search_snippet")
            self.assertEqual(built["package"]["fields"]["pin_count"]["typ"], 2)
            self.assertEqual(built["electrical"]["r_cold"]["typ"], 0.014)

    @unittest.skipUnless(fastpath.BSPICE.exists(), "BetterSPICE is not installed on this machine")
    def test_assess_existing_relay_fixture(self):
        r = fastpath.assess_bspart(ROOT / "tests" / "fixtures" / "jzc-11fh-012-1h1l.bspart", source_level="pdf")
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["validate"]["errors"], 0)
        self.assertEqual(r["validate"]["warnings"], 0)
        self.assertEqual(r["source"]["level"], "pdf")
        self.assertEqual(r["risk"]["level"], "high")  # high-risk kind; quick review recommended


if __name__ == "__main__":
    unittest.main()
