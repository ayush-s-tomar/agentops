"""Tests for Trace Explorer's preview and export row handling."""

import unittest

import pandas as pd

from dashboard.trace_view import prepare_trace_views


class PrepareTraceViewsTests(unittest.TestCase):
    def test_preview_is_limited_but_export_keeps_all_rows(self):
        rows = pd.DataFrame(
            {
                "started_at_fmt": pd.date_range("2026-01-01", periods=600, freq="s"),
                "run_id": [f"run-{index}" for index in range(600)],
            }
        )

        preview, export = prepare_trace_views(rows)

        self.assertEqual(len(preview), 500)
        self.assertEqual(len(export), 600)
        self.assertEqual(preview.iloc[0]["run_id"], "run-599")
        self.assertEqual(export.iloc[-1]["run_id"], "run-0")

    def test_custom_preview_limit_does_not_change_export(self):
        rows = pd.DataFrame(
            {
                "started_at_fmt": pd.date_range("2026-01-01", periods=3, freq="s"),
                "run_id": ["run-0", "run-1", "run-2"],
            }
        )

        preview, export = prepare_trace_views(rows, preview_limit=1)

        self.assertEqual(len(preview), 1)
        self.assertEqual(len(export), 3)
        self.assertEqual(preview.iloc[0]["run_id"], "run-2")


if __name__ == "__main__":
    unittest.main()
