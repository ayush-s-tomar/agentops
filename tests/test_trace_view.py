"""Tests for Trace Explorer's preview and export row handling."""

import unittest

import pandas as pd

from dashboard.trace_view import (
    filter_trace_rows,
    prepare_trace_views,
    should_fallback_to_all_available,
)


class PrepareTraceViewsTests(unittest.TestCase):
    def test_empty_selected_window_falls_back_when_database_has_traces(self):
        self.assertTrue(
            should_fallback_to_all_available(
                "7 days",
                database_trace_count=10,
                window_trace_count=0,
            )
        )

    def test_empty_selected_window_does_not_fallback_when_database_is_empty(self):
        self.assertFalse(
            should_fallback_to_all_available(
                "7 days",
                database_trace_count=0,
                window_trace_count=0,
            )
        )
    def test_search_treats_regex_metacharacters_as_literal_text(self):
        rows = pd.DataFrame(
            {
                "agent_name": ["ExampleAgent", "OtherAgent"],
                "step_name": ["research [docs]", "research docs"],
                "run_id": ["run-1", "run-2"],
                "error": [None, None],
            }
        )

        result = filter_trace_rows(rows, "[")

        self.assertEqual(result["run_id"].tolist(), ["run-1"])

    def test_search_is_case_insensitive_and_empty_search_keeps_all_rows(self):
        rows = pd.DataFrame(
            {
                "agent_name": ["ExampleAgent", "OtherAgent"],
                "step_name": ["research", "draft"],
                "run_id": ["run-1", "run-2"],
                "error": [None, None],
            }
        )

        self.assertEqual(filter_trace_rows(rows, "EXAMPLE")["run_id"].tolist(), ["run-1"])
        self.assertEqual(len(filter_trace_rows(rows, "  ")), 2)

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
