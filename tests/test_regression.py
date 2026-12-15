"""Database-free tests for AgentOps evaluation-regression checks."""

import unittest
from unittest.mock import patch

from eval.regression import check_regression


class CheckRegressionTests(unittest.TestCase):
    @patch("eval.regression.fetch_eval_runs", return_value=[])
    def test_no_scores_has_no_regression(self, _fetch):
        result = check_regression("ResearchAgent")
        self.assertIsNone(result["latest_score"])
        self.assertIsNone(result["baseline"])
        self.assertFalse(result["regressed"])

    @patch(
        "eval.regression.fetch_eval_runs",
        return_value=[{"score": 0.84}],
    )
    def test_single_score_does_not_claim_a_baseline(self, _fetch):
        result = check_regression("ResearchAgent")
        self.assertEqual(result["latest_score"], 0.84)
        self.assertIsNone(result["baseline"])
        self.assertFalse(result["regressed"])

    @patch(
        "eval.regression.fetch_eval_runs",
        return_value=[
            {"score": 0.69},
            {"score": 0.80},
            {"score": 0.82},
            {"score": 0.78},
        ],
    )
    def test_score_drop_beyond_threshold_is_flagged(self, fetch):
        result = check_regression("ResearchAgent", window=3, threshold=0.10)
        self.assertAlmostEqual(result["baseline"], 0.80)
        self.assertTrue(result["regressed"])
        fetch.assert_called_once_with(agent_name="ResearchAgent", limit=4)

    @patch(
        "eval.regression.fetch_eval_runs",
        return_value=[{"score": 0.70}, {"score": 0.80}],
    )
    def test_drop_equal_to_threshold_is_not_flagged(self, _fetch):
        result = check_regression("ResearchAgent", window=5, threshold=0.10)
        self.assertAlmostEqual(result["baseline"], 0.80)
        self.assertFalse(result["regressed"])

    @patch(
        "eval.regression.fetch_eval_runs",
        return_value=[{"score": 0.79}, {"score": 0.80}, {"score": 0.90}],
    )
    def test_baseline_uses_only_earlier_scores(self, _fetch):
        result = check_regression("ResearchAgent", window=2, threshold=0.10)
        self.assertAlmostEqual(result["baseline"], 0.85)
        self.assertFalse(result["regressed"])


if __name__ == "__main__":
    unittest.main()
