import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

from resilience_lab.exercise import analyze_exercise

EXERCISE_PATH = Path(__file__).resolve().parents[1] / "examples" / "recovery-exercise.json"


class ExerciseTests(unittest.TestCase):
    def setUp(self):
        self.example = json.loads(EXERCISE_PATH.read_text(encoding="utf-8"))

    def test_timeline_records_detection_and_sampled_recovery(self):
        result = analyze_exercise(self.example)
        self.assertEqual(result["outcome"], "recovered")
        self.assertEqual([item["diagnosis"]["hypothesis"] for item in result["timeline"]],
                         ["no anomaly detected", "high CPU usage", "no anomaly detected"])
        self.assertEqual(result["actions_executed"], [])
        self.assertIn("no remediation or causation", result["limitations"][0])

    def test_unresolved_and_no_anomaly(self):
        self.example["samples"] = self.example["samples"][:2]
        self.assertEqual(analyze_exercise(self.example)["outcome"], "unresolved")
        self.example["samples"] = self.example["samples"][:1]
        self.assertEqual(analyze_exercise(self.example)["outcome"], "no_anomaly")

    def test_rejects_invalid_timeline(self):
        invalid = []
        case = copy.deepcopy(self.example)
        case["samples"][1]["timestamp"] = case["samples"][0]["timestamp"]
        invalid.append(case)
        case = copy.deepcopy(self.example)
        case["samples"][1]["timestamp"] = "2026-01-01T10:01:00"
        invalid.append(case)
        case = copy.deepcopy(self.example)
        case["samples"][1]["observation"]["service"] = "other"
        invalid.append(case)
        case = copy.deepcopy(self.example)
        case["samples"][1]["observation"]["cpu_percent"] = 101
        invalid.append(case)
        case = copy.deepcopy(self.example)
        case["samples"] = []
        invalid.append(case)
        for item in invalid:
            with self.subTest(item=item), self.assertRaises(ValueError):
                analyze_exercise(item)

    def test_cli_exercise(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--exercise", str(EXERCISE_PATH)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout)["outcome"], "recovered")


if __name__ == "__main__":
    unittest.main()
