import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from resilience_lab.simulation import Observation, diagnose, observation_from_dict, run_scenario


class SimulationTests(unittest.TestCase):
    def test_each_scenario_produces_expected_hypothesis(self):
        expectations = {
            "healthy": "no anomaly detected",
            "process-restarts": "process restart detected",
            "high-cpu": "high CPU usage",
            "high-memory": "high memory usage",
        }
        for scenario, hypothesis in expectations.items():
            with self.subTest(scenario=scenario):
                report = run_scenario(scenario)
                self.assertEqual(report["diagnosis"]["hypothesis"], hypothesis)
                self.assertEqual(report["actions_executed"], [])
                self.assertEqual(report["mode"], "simulation")

    def test_thresholds_and_precedence(self):
        self.assertEqual(diagnose(Observation("api", 0, 89, 89)).hypothesis, "no anomaly detected")
        self.assertEqual(diagnose(Observation("api", 1, 90, 90)).hypothesis, "high memory usage")
        self.assertEqual(diagnose(Observation("api", 0, 90, 0)).hypothesis, "high CPU usage")

    def test_cli_emits_json(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "high-cpu"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout)["diagnosis"]["hypothesis"], "high CPU usage")

    def test_cli_rejects_unknown_scenario(self):
        result = subprocess.run(
            [sys.executable, "-m", "resilience_lab.cli", "--scenario", "unknown"],
            capture_output=True, text=True,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_observation_validation(self):
        valid = {"service": "api", "restart_count": 1, "cpu_percent": 90, "memory_percent": 20}
        self.assertEqual(observation_from_dict(valid).service, "api")
        for change in ({"restart_count": True}, {"cpu_percent": 101}, {"memory_percent": -1},
                       {"service": " "}, {"cpu_percent": 2.5}, {"extra": 1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                observation_from_dict({**valid, **change})
        with self.assertRaises(ValueError):
            observation_from_dict({"service": "api"})

    def test_cli_observation_examples(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        for filename, hypothesis in [
            ("healthy.json", "no anomaly detected"),
            ("process-restarts.json", "process restart detected"),
            ("high-memory.json", "high memory usage"),
            ("high-cpu.json", "high CPU usage"),
        ]:
            with self.subTest(filename=filename):
                path = examples / filename
                result = subprocess.run(
                    [sys.executable, "-m", "resilience_lab.cli", "--file", str(path)],
                    capture_output=True, text=True, check=True,
                )
                report = json.loads(result.stdout)
                self.assertEqual(report["observation"], json.loads(path.read_text(encoding="utf-8")))
                self.assertEqual(report["diagnosis"]["hypothesis"], hypothesis)
                self.assertIsNone(report["scenario"])
                self.assertEqual(report["mode"], "simulation")
                self.assertEqual(report["actions_executed"], [])

    def test_cli_reads_observation_file_and_rejects_bad_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "observation.json"
            path.write_text(json.dumps({"service": "orders", "restart_count": 0,
                                        "cpu_percent": 95, "memory_percent": 30}), encoding="utf-8")
            command = [sys.executable, "-m", "resilience_lab.cli", "--file", str(path)]
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            report = json.loads(result.stdout)
            self.assertEqual(report["observation"]["service"], "orders")
            self.assertEqual(report["actions_executed"], [])
            path.write_text("{", encoding="utf-8")
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
