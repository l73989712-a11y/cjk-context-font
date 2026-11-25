"""R3 regression checks for strict evidence gates and CLI exit semantics."""

from __future__ import annotations

import os
import subprocess
import sys
import unittest
from pathlib import Path

from r2_quality_harness import exit_code, local_quality


class _Locator:
    def __init__(self, value: str | None):
        self.value = value

    def get_attribute(self, _name: str):
        return self.value


class _Page:
    def __init__(self, enabled: str = "true"):
        self.enabled = enabled

    def locator(self, selector: str):
        if selector == "html":
            return _Locator(self.enabled)
        raise AssertionError(f"unexpected selector: {selector}")


def valid_cdp():
    return [
        {"selector": "#ja", "status": "ok", "fonts": [{"familyName": "Noto Sans JP", "glyphCount": 8}]},
        {"selector": "#zh", "status": "ok", "fonts": [{"familyName": "Microsoft YaHei UI", "glyphCount": 8}]},
        {"selector": "#hant", "status": "ok", "fonts": [{"familyName": "Microsoft JhengHei UI", "glyphCount": 8}]},
        {"selector": "#dynamic p", "status": "ok", "fonts": [{"familyName": "Noto Sans JP", "glyphCount": 8}]},
    ]


def valid_inputs():
    initial = {
        "ja": True, "zh": True, "hant": True, "nicoWbr": True, "nicoKana": True,
        "complexApplied": False, "dynamicCount": 4,
        "jaFont": '"Noto Sans JP", sans-serif',
        "zhFont": '"Microsoft YaHei UI", sans-serif',
        "hantFont": '"Microsoft JhengHei UI", sans-serif',
    }
    final = {"dynamicApplied": 100, "dynamicCount": 100, "wrappers": 0, "rubyWrappers": 0, "rubyApplied": 0,
             "dynamicLanguage": "ja", "dynamicFont": '"Noto Sans JP", sans-serif'}
    diagnostics = {"counters": {"mutationRecords": 3}, "queueLength": 0, "pendingMutationRoots": 0, "lastError": ""}
    visual = {
        "screenshotCapture": "PASS", "comparability": "PASS",
        "visualReview": "UNKNOWN", "visualQuality": "UNKNOWN",
    }
    return initial, final, diagnostics, visual


class R3QualityGateTest(unittest.TestCase):
    def test_valid_local_evidence_passes_all_required_samples(self):
        initial, final, diagnostics, visual = valid_inputs()
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["deterministicOverall"], "PASS")
        self.assertEqual(result["overall"], "PARTIAL")
        self.assertEqual(result["statuses"]["L4"], "UNKNOWN")
        self.assertTrue(all(item["valid"] for item in result["assertions"]["cdpChecks"].values()))

    def test_missing_cdp_sample_cannot_pass(self):
        initial, final, diagnostics, visual = valid_inputs()
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp()[:-1])
        self.assertEqual(result["overall"], "FAIL")
        self.assertFalse(result["assertions"]["cdpChecks"]["#dynamic p"]["valid"])

    def test_wrong_css_and_language_cannot_pass(self):
        initial, final, diagnostics, visual = valid_inputs()
        initial["ja"] = False
        initial["zhFont"] = "Arial, sans-serif"
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["statuses"]["L1"], "FAIL")
        self.assertEqual(result["statuses"]["L2"], "FAIL")  # L2 checks the CSS stack, independently of L1.

        initial["zhFont"] = ""
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["statuses"]["L2"], "FAIL")

    def test_wrong_actual_font_cannot_pass(self):
        initial, final, diagnostics, visual = valid_inputs()
        cdp = valid_cdp()
        cdp[1]["fonts"] = [{"familyName": "Arial", "glyphCount": 8}]
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, cdp)
        self.assertEqual(result["statuses"]["L3"], "FAIL")

    def test_wrong_primary_css_with_allowed_fallback_fails(self):
        initial, final, diagnostics, visual = valid_inputs()
        initial["jaFont"] = 'Arial, "Noto Sans JP", sans-serif'
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["statuses"]["L2"], "FAIL")

    def test_mixed_wrong_rendered_font_fails(self):
        initial, final, diagnostics, visual = valid_inputs()
        cdp = valid_cdp()
        cdp[0]["fonts"].append({"familyName": "Microsoft YaHei UI", "glyphCount": 3})
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, cdp)
        self.assertEqual(result["statuses"]["L3"], "FAIL")

    def test_stale_dynamic_language_and_font_fail(self):
        initial, final, diagnostics, visual = valid_inputs()
        final.update(dynamicLanguage="zh-Hans", dynamicFont="Microsoft YaHei UI")
        cdp = valid_cdp()
        cdp[-1]["fonts"] = [{"familyName": "Microsoft YaHei UI", "glyphCount": 7}]
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, cdp)
        for layer in ("L1", "L2", "L3"):
            self.assertEqual(result["statuses"][layer], "FAIL")

    def test_queue_or_ruby_protection_violation_fails(self):
        initial, final, diagnostics, visual = valid_inputs()
        diagnostics["queueLength"] = 1
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["statuses"]["stability"], "FAIL")
        diagnostics["queueLength"] = 0
        final["rubyApplied"] = 1
        result = local_quality(_Page(), initial, final, diagnostics, diagnostics, visual, valid_cdp())
        self.assertEqual(result["statuses"]["stability"], "FAIL")

    def test_missing_status_cannot_exit_success(self):
        self.assertEqual(exit_code({}), 2)
        self.assertEqual(exit_code({"status": "INVALID"}), 2)

    def test_cli_exit_code_distinguishes_fail_and_incomplete(self):
        self.assertEqual(exit_code({"status": "PASS"}), 0)
        self.assertEqual(exit_code({"status": "FAIL"}), 1)
        self.assertEqual(exit_code({"status": "PARTIAL"}), 2)

        harness = Path(__file__).with_name("r2_quality_harness.py")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(harness.parent)
        command = [
            sys.executable, "-c",
            "from r2_quality_harness import exit_code; raise SystemExit(exit_code({'status':'FAIL'}))",
        ]
        completed = subprocess.run(command, cwd=harness.parent, env=env, capture_output=True, text=True)
        self.assertEqual(completed.returncode, 1, completed.stderr)


if __name__ == "__main__":
    unittest.main()
