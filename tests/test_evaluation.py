import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from resilience_lab.evaluation import evaluate

EVALUATION_PATH = Path(__file__).resolve().parents[1] / "examples" / "evaluation.json"


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.cases = json.loads(EVALUATION_PATH.read_text(encoding="utf-8"))

    def test_boundary_and_overlapping_signals(self):
        report = evaluate(self.cases)
        self.assertEqual(report, {"total": 8, "correct": 8, "incorrect": 0, "mismatches": []})

    def test_mismatch_keeps_both_hypotheses(self):
        self.cases[1]["expected_hypothesis"] = "no anomaly detected"
        self.assertEqual(evaluate(self.cases[:2]), {
            "total": 2, "correct": 1, "incorrect": 1,
            "mismatches": [{"id": "cpu-at-threshold", "expected_hypothesis": "no anomaly detected",
                            "actual_hypothesis": "high CPU usage"}],
        })

    def test_empty_fixture(self):
        self.assertEqual(evaluate([]), {"total": 0, "correct": 0, "incorrect": 0, "mismatches": []})

    def test_rejects_invalid_cases(self):
        with self.assertRaisesRegex(ValueError, "array"):
            evaluate({})
        case = self.cases[1]
        for invalid in (None, {}, {**case, "id": " "}, {**case, "extra": True}, self.cases[0],
                        {**case, "expected_hypothesis": []}, {**case, "expected_hypothesis": "unknown"}):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "case 2"):
                evaluate([self.cases[0], invalid])

    def test_cli_example(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--evaluate", str(EVALUATION_PATH)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout), evaluate(self.cases))

    def test_cli_invalid_observation_produces_no_partial_score(self):
        self.cases[1]["observation"]["cpu_percent"] = 101
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.json"
            path.write_text(json.dumps(self.cases), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-m", "resilience_lab.cli", "--evaluate", str(path)],
                capture_output=True, text=True,
            )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("case 2", result.stderr)
        self.assertIn("cpu_percent", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
