"""Offline negative checks for R2's public quality gate."""

from __future__ import annotations

import unittest

from r2_quality_harness import public_quality


def raw_case(**overrides):
    value = {
        "status": "PASS",
        "contentEvidence": "PASS",
        "visualEvidence": "PASS",
        "dom": {
            "enabled": "true",
            "appliedCount": 10,
            "wrapperCount": 0,
            "textLength": 100,
            "sample": [{"fontFamily": "Noto Sans JP"}],
        },
        "cdpFonts": [{"fonts": [{"glyphCount": 3}]}],
    }
    value.update(overrides)
    return value


class R2QualityGateTest(unittest.TestCase):
    def test_unknown_content_cannot_be_reported_as_pass(self):
        raw = raw_case(
            contentEvidence="DEGRADED",
            dom={"enabled": "true", "appliedCount": 0, "wrapperCount": 0, "textLength": 0, "sample": []},
            cdpFonts=[],
        )
        result = public_quality(raw)
        self.assertEqual(result["overall"], "PARTIAL")
        self.assertEqual(result["statuses"]["content"], "UNKNOWN")
        self.assertEqual(result["statuses"]["extension"], "UNKNOWN")

    def test_empty_cdp_font_result_is_unknown(self):
        result = public_quality(raw_case(cdpFonts=[]))
        self.assertEqual(result["overall"], "PARTIAL")
        self.assertEqual(result["statuses"]["L3"], "UNKNOWN")

    def test_page_failure_is_not_pass(self):
        result = public_quality(raw_case(status="BLOCKED"))
        self.assertEqual(result["overall"], "PARTIAL")
        self.assertEqual(result["statuses"]["execution"], "BLOCKED")

    def test_wrapper_failure_is_fail(self):
        result = public_quality(raw_case(dom={"enabled": "true", "appliedCount": 10, "wrapperCount": 2, "textLength": 100, "sample": [{"fontFamily": "Noto Sans JP"}]}))
        self.assertEqual(result["overall"], "FAIL")
        self.assertEqual(result["statuses"]["stability"], "FAIL")


if __name__ == "__main__":
    unittest.main()
