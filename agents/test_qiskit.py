import os
import tempfile
import time
import unittest
from unittest.mock import patch

import numpy as np
from fastapi.testclient import TestClient

from agents import pq_crypto, qiskit_backend
from agents.qiskit_backend import QiskitRunner, bfdcqo_circuit, engine_fidelity, shots_for_99
from agents.quantum_engine import Qubo, _Space

NO_AI = {"ANTHROPIC_API_KEY": "", "ANTHROPIC_AUTH_TOKEN": "", "GROQ_API_KEY": "", "SW_AI_PROVIDER": ""}
_keys = tempfile.TemporaryDirectory()
_old_key_dir = os.environ.get("SW_KEY_DIR")


def setUpModule():
    os.environ["SW_KEY_DIR"] = _keys.name
    pq_crypto.reset_key_cache()


def tearDownModule():
    if _old_key_dir is None:
        os.environ.pop("SW_KEY_DIR", None)
    else:
        os.environ["SW_KEY_DIR"] = _old_key_dir
    pq_crypto.reset_key_cache()


def sample_qubo(seed: int = 3) -> Qubo:
    rng = np.random.default_rng(seed)
    return Qubo(rng.normal(size=8), np.triu(rng.normal(size=(8, 8)), 1), labels=[f"fix{i}" for i in range(8)])


class CircuitTest(unittest.TestCase):
    def test_qiskit_circuit_gives_the_engines_state(self):
        space = _Space(sample_qubo())
        for bias in (np.zeros(8), np.random.default_rng(1).uniform(-1, 1, 8)):
            self.assertAlmostEqual(engine_fidelity(space, bias), 1.0, places=9)

    def test_circuit_measures_every_qubit(self):
        circuit = bfdcqo_circuit(_Space(sample_qubo()), np.zeros(8))
        self.assertEqual((circuit.num_qubits, circuit.num_clbits), (8, 8))

    def test_shots_for_99(self):
        self.assertEqual(shots_for_99(0.5), 7)
        self.assertEqual(shots_for_99(0.1), 44)
        self.assertIsNone(shots_for_99(0.0))


class SimulatorRunTest(unittest.TestCase):
    def test_simulator_run_finds_the_optimum_at_the_expected_rate(self):
        run = QiskitRunner().start("INC-T", sample_qubo(), "simulator", 2000, seed=7)
        self.assertEqual(run.status, "done", run.message)
        self.assertTrue(run.found_optimum)
        self.assertAlmostEqual(run.fidelity_with_engine, 1.0, places=6)
        self.assertLess(abs(run.measured_best_share - run.ideal_best_share), 0.05)
        self.assertGreater(run.transpiled_two_qubit, 0)
        self.assertIn("OPENQASM 2.0", run.qasm)

    def test_ibm_needs_a_key(self):
        with patch.dict("os.environ", {"IBM_QUANTUM_TOKEN": ""}):
            run = QiskitRunner().start("INC-T", sample_qubo(), "ibm", 1000, seed=7)
        self.assertEqual(run.status, "error")
        self.assertIn("IBM_QUANTUM_TOKEN", run.message)


class FakeJob:
    """Stands in for an IBM job: queued on the first check, done on the next."""

    def __init__(self, circuit, shots):
        from qiskit.primitives import StatevectorSampler

        self.checks = 0
        self._result = StatevectorSampler(seed=5).run([circuit], shots=shots).result()

    def job_id(self):
        return "fake-job-1"

    def status(self):
        self.checks += 1
        return "QUEUED" if self.checks == 1 else "DONE"

    def result(self):
        return self._result

    def metrics(self):
        return {"usage": {"quantum_seconds": 2}}


class FakeSampler:
    def __init__(self, mode):
        self.backend = mode

    def run(self, pubs, shots):
        return FakeJob(pubs[0], shots)


class FakeService:
    def __init__(self, **kwargs):
        from qiskit.providers.fake_provider import GenericBackendV2

        self.device = GenericBackendV2(num_qubits=12, seed=1)

    def least_busy(self, **kwargs):
        return self.device

    def backend(self, name):
        return self.device


class IbmRunTest(unittest.TestCase):
    def test_hardware_path_queues_then_scores_the_result(self):
        import qiskit_ibm_runtime

        runner = QiskitRunner()
        with patch.dict("os.environ", {"IBM_QUANTUM_TOKEN": "test-token", "IBM_QUANTUM_BACKEND": ""}), \
                patch.object(qiskit_ibm_runtime, "QiskitRuntimeService", FakeService), \
                patch.object(qiskit_ibm_runtime, "SamplerV2", FakeSampler):
            run = runner.start("INC-H", sample_qubo(), "ibm", 1000, seed=7)
            self.assertEqual(run.status, "queued", run.message)
            self.assertEqual(run.job_id, "fake-job-1")
            self.assertEqual(runner.refresh(run.id).status, "queued")
            run = runner.refresh(run.id)
        self.assertEqual(run.status, "done", run.message)
        self.assertTrue(run.found_optimum)
        self.assertEqual(run.quantum_seconds, 2)
        self.assertIn("real hardware", run.backend)

    def test_errors_never_show_the_key(self):
        with patch.dict("os.environ", {"IBM_QUANTUM_TOKEN": "secret-123"}):
            self.assertNotIn("secret-123", qiskit_backend._safe_error(RuntimeError("bad token secret-123")))


class QiskitApiTest(unittest.TestCase):
    def test_runs_endpoint(self):
        from api.approver_auth import require_approver
        from api.main import app
        from api.operations_routes import coordinator

        with TestClient(app) as client, patch.dict("os.environ", {**NO_AI, "IBM_QUANTUM_TOKEN": ""}):
            app.dependency_overrides[require_approver] = lambda: "noc_shift_manager"  # signed in
            self.addCleanup(app.dependency_overrides.clear)
            client.post("/api/ops/reset")
            client.post("/api/ops/batches/next")
            incident_id = next(iter(coordinator.incidents))
            for _ in range(300):  # the agents run in the background
                if coordinator.get(incident_id).quantum is not None:
                    break
                time.sleep(0.1)
            url = f"/api/qiskit/incidents/{incident_id}/runs"
            self.assertEqual(client.get("/api/qiskit/status").json()["ibm_key"], False)
            self.assertEqual(client.post(url, json={"target": "simulator", "shots": 123}).status_code, 422)
            self.assertEqual(client.post(url, json={"target": "ibm", "shots": 1000}).status_code, 401)  # not signed in
            body = client.post(url, json={"target": "simulator", "shots": 500}).json()
            self.assertEqual(body["status"], "done", body["message"])
            self.assertTrue(body["agrees_with_engine"] is not None)
            self.assertEqual(len(client.get(url).json()), 1)
            client.post("/api/ops/reset")
            self.assertEqual(client.get("/api/qiskit/incidents/INC-0001/runs").status_code, 404)


if __name__ == "__main__":
    unittest.main()
