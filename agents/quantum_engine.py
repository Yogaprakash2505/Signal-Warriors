"""Quantum optimisation engine shared by every quantum solver in the project.

Every decision (which incident fixes to apply, which backhaul path each
tower uses, where to put emergency sites, which channel each cell uses) is
written as a QUBO: minimise

    E(x) = const + sum_i a_i x_i + sum_{i<j} B_ij x_i x_j,   x_i in {0, 1}

with one qubit per binary choice. The QUBO is then solved three ways:

1. BF-DCQO, bias-field digitized counterdiabatic quantum optimisation
   (Cadavid, Dalal, Simen, Solano and Hegade, arXiv:2405.13898, 2024; used by
   Kipu Quantum on IBM hardware in 2025). It is non-variational: no classical
   optimiser tunes circuit angles. The circuit is a digitized (Trotterized)
   evolution under

       H(lambda) = (1 - lambda) H_i + lambda H_f + d(lambda)/dt * A(lambda)

   where H_f is the problem Hamiltonian, H_i = sum_k (-X_k + b_k Z_k) is a
   transverse field plus bias fields b_k, and A is the first-order
   nested-commutator approximation of the adiabatic gauge potential,
   A = i alpha(lambda) [H, dH/dlambda]. The counterdiabatic term A suppresses
   transitions out of the ground state, so a short circuit lands near the
   optimum. After each run the best measured samples (CVaR tail) give the
   average spin <Z_k>; those become the next run's bias fields, so each
   iteration starts closer to the answer.
2. QAOA (Farhi, Goldstone and Gutmann, 2014), the standard variational
   baseline: alternating cost and mixer layers with angles tuned by COBYLA.
3. Exact enumeration of all 2^n answers, which gives the true optimum. It
   grades both quantum answers, so "optimal" is checked, never assumed.

Simulation: there is no quantum hardware here. The state vector (2^n complex
amplitudes, up to 18 qubits) is simulated exactly with numpy, which is an
ideal noise-free device. Exact enumeration is only possible because the
problems are small; it is what makes the grading trustworthy.
"""

from __future__ import annotations

import math
import time

import numpy as np
from pydantic import BaseModel, Field
from scipy.optimize import minimize

MAX_QUBITS = 18
BACKEND = "Exact state-vector simulator (numpy, CPU), ideal noise-free device; no quantum hardware"

# BF-DCQO settings
BF_ITERATIONS = 12  # maximum bias-field iterations
BF_STALL = 3  # stop after this many iterations without a better measured answer
BF_SHOTS_PER_ITERATION = 200
BF_TROTTER_STEPS = 4
BF_TOTAL_TIME = 0.5  # short: impulse regime, the counterdiabatic term does the work
BF_CVAR = 0.1  # share of best samples that set the next bias fields
SHOTS = 1000

# QAOA baseline settings
QAOA_SMALL = {"layers": 3, "restarts": 3, "maxiter": 120}
QAOA_LARGE = {"layers": 2, "restarts": 2, "maxiter": 60}


class Qubo:
    """minimise const + sum a_i x_i + sum_{i<j} B_ij x_i x_j over x in {0,1}^n."""

    def __init__(self, linear, quadratic, constant: float = 0.0, labels: list[str] | None = None):
        a = np.asarray(linear, dtype=float).copy()
        q = np.asarray(quadratic, dtype=float)
        n = len(a)
        if q.shape != (n, n):
            raise ValueError("quadratic must be an n x n matrix")
        if n > MAX_QUBITS:
            raise ValueError(f"{n} qubits is more than the simulator limit of {MAX_QUBITS}")
        a += np.diag(q)  # x_i^2 = x_i
        self.n = n
        self.linear = a
        self.quadratic = np.triu(q, 1) + np.tril(q, -1).T  # strictly upper, pairs counted once
        self.constant = float(constant)
        self.labels = labels or [f"x{i}" for i in range(n)]

    def energy(self, bits) -> float:
        x = np.asarray(bits, dtype=float)
        return float(self.constant + x @ self.linear + x @ self.quadratic @ x)

    def ising(self):
        """Spin form with x = (1 - z) / 2: E = c + sum h_i z_i + sum_{i<j} J_ij z_i z_j."""
        b = self.quadratic
        h = -self.linear / 2 - (b.sum(axis=1) + b.sum(axis=0)) / 4
        j = b / 4
        c = self.constant + self.linear.sum() / 2 + b.sum() / 4
        return h, j, c


class CostFunction:
    """Any cost over n bits, given as the exact cost of every one of the 2^n answers
    (bit q of the index = variable q). It is the diagonal of a cost Hamiltonian made of
    Z-terms of any order (k-body), so non-quadratic models are solved without approximation."""

    def __init__(self, energies, labels: list[str] | None = None):
        energies = np.asarray(energies, dtype=float)
        n = int(round(math.log2(len(energies))))
        if 2 ** n != len(energies):
            raise ValueError("energies must have length 2^n")
        if n > MAX_QUBITS:
            raise ValueError(f"{n} qubits is more than the simulator limit of {MAX_QUBITS}")
        self.n = n
        self.energies = energies
        self.labels = labels or [f"x{i}" for i in range(n)]

    def energy(self, bits) -> float:
        return float(self.energies[sum(int(b) << q for q, b in enumerate(bits))])


def walsh_coefficients(energies: np.ndarray) -> np.ndarray:
    """c[S] with E(z) = sum_S c[S] prod_{i in S} z_i (z = +1 for bit 0, -1 for bit 1); S is a bit mask."""
    c = np.asarray(energies, dtype=float).copy()
    h = 1
    while h < len(c):
        c = c.reshape(-1, 2, h)
        a, b = c[:, 0, :].copy(), c[:, 1, :].copy()
        c[:, 0, :], c[:, 1, :] = a + b, a - b
        c = c.reshape(-1)
        h *= 2
    return c / len(c)


class _Space:
    """Basis-state tables for n qubits (bit q of the index = qubit q)."""

    def __init__(self, problem):
        n = problem.n
        self.n = n
        self.index = np.arange(2 ** n)
        self.bits = ((self.index[:, None] >> np.arange(n)) & 1).astype(np.int8)
        bits = self.bits.astype(float)
        self.z = 1.0 - 2.0 * bits  # spin value of each qubit in each basis state
        if isinstance(problem, Qubo):
            self.energies = problem.constant + bits @ problem.linear + np.einsum("si,ij,sj->s", bits, problem.quadratic, bits)
            h, j, mean = problem.ising()
            self.higher_order_terms = 0
        else:
            self.energies = problem.energies
            c = walsh_coefficients(self.energies)
            mean = c[0]
            h = np.array([c[1 << i] for i in range(n)])
            j = np.zeros((n, n))
            for a in range(n):
                for b in range(a + 1, n):
                    j[a, b] = c[(1 << a) | (1 << b)]
            order = _popcount(self.index)
            tolerance = 1e-9 * max(1.0, float(np.abs(c).max()))
            self.higher_order_terms = int(np.count_nonzero((order >= 3) & (np.abs(c) > tolerance)))
        scale = max(float(np.abs(h).max(initial=0)), float(np.abs(j).max(initial=0)), 1e-12)
        self.h = h / scale
        self.j_sym = (j + j.T) / scale
        # Normalised problem Hamiltonian diagonal: the exact cost (all orders), centred.
        self.hf = (self.energies - mean) / scale
        self.zj = self.z @ self.j_sym  # sum_j J_kj z_j for each k, per basis state (2-body part, for the CD term)
        best = float(self.energies.min())
        tolerance = 1e-9 * max(1.0, abs(best))
        self.best_energy = best
        self.optimal = self.energies <= best + tolerance
        self.pairs = int(np.count_nonzero(np.abs(np.triu(j, 1)) > 1e-12 * scale))


def _pairs(array: np.ndarray, q: int) -> np.ndarray:
    """View with axis 1 = value of qubit q (index = high * 2^(q+1) + bit * 2^q + low)."""
    return array.reshape(-1, 2, 1 << q)


def _rx(psi, space, q, theta):
    """exp(-i theta X_q)."""
    v = _pairs(psi, q)
    c, s = math.cos(theta), -1j * math.sin(theta)
    out = np.empty_like(v)
    out[:, 0, :] = c * v[:, 0, :] + s * v[:, 1, :]
    out[:, 1, :] = c * v[:, 1, :] + s * v[:, 0, :]
    return out.reshape(-1)


def _apply_y(psi, space, q):
    """Y_q |0> = i|1>, Y_q |1> = -i|0>."""
    v = _pairs(psi, q)
    out = np.empty_like(v)
    out[:, 0, :] = -1j * v[:, 1, :]
    out[:, 1, :] = 1j * v[:, 0, :]
    return out.reshape(-1)


def _cd_rotation(psi, q, d):
    """exp(-i Y_q D), D diagonal and independent of qubit q (d = its values per basis state)."""
    v = _pairs(psi, q)
    angle = _pairs(d, q)[:, 0, :]
    cos, sin = np.cos(angle), np.sin(angle)
    out = np.empty_like(v)
    # cos(D) psi - i sin(D) Y psi, with Y as in _apply_y
    out[:, 0, :] = cos * v[:, 0, :] - sin * v[:, 1, :]
    out[:, 1, :] = cos * v[:, 1, :] + sin * v[:, 0, :]
    return out.reshape(-1)


# ---------- Pauli algebra for the counterdiabatic coefficient alpha(lambda) ----------
# A Pauli string is (x, z) bit masks: P = i^{|x & z|} X^x Z^z, so Y = i X Z.

def _popcount(values):
    return np.bitwise_count(np.asarray(values, dtype=np.uint64)).astype(np.int64)


def _commutator(a, b):
    """[A, B] for Pauli sums given as (x, z, coeff) arrays. Returns the same form."""
    ax, az, ac = a
    bx, bz, bc = b
    x1, z1, c1 = ax[:, None], az[:, None], ac[:, None]
    x2, z2, c2 = bx[None, :], bz[None, :], bc[None, :]
    anti = (_popcount((x1 & z2) ^ (z1 & x2)) % 2) == 1  # only anticommuting pairs survive
    x = (x1 ^ x2)
    z = (z1 ^ z2)
    exponent = (_popcount(x1 & z1) + _popcount(x2 & z2) - _popcount(x & z) + 2 * _popcount(z1 & x2)) % 4
    coeff = 2 * c1 * c2 * (1j ** exponent)  # AB - BA = 2AB when they anticommute
    x, z, coeff = x[anti], z[anti], coeff[anti]
    if len(coeff) == 0:
        return np.zeros(0, np.uint64), np.zeros(0, np.uint64), np.zeros(0, complex)
    keys = (x.astype(np.uint64) << np.uint64(32)) | z.astype(np.uint64)
    unique, inverse = np.unique(keys, return_inverse=True)
    summed = np.zeros(len(unique), complex)
    np.add.at(summed, inverse, coeff)
    return unique >> np.uint64(32), unique & np.uint64(0xFFFFFFFF), summed


def _norm2(op) -> float:
    return float(np.sum(np.abs(op[2]) ** 2))


def _pauli_sum(terms):
    x = np.array([t[0] for t in terms], dtype=np.uint64)
    z = np.array([t[1] for t in terms], dtype=np.uint64)
    c = np.array([t[2] for t in terms], dtype=complex)
    return x, z, c


def _hamiltonians(space: _Space, bias: np.ndarray):
    n = space.n
    hi = [(1 << k, 0, -1.0) for k in range(n)] + [(0, 1 << k, float(bias[k])) for k in range(n)]
    hf = [(0, 1 << k, float(space.h[k])) for k in range(n)]
    hf += [(0, (1 << i) | (1 << j), float(space.j_sym[i, j])) for i in range(n) for j in range(i + 1, n) if space.j_sym[i, j]]
    return hi, hf


def cd_alpha(space: _Space, bias: np.ndarray, lam: float) -> tuple[float, tuple]:
    """First-order nested-commutator coefficient: alpha = -||C||^2 / ||[H, C]||^2,
    with C = [H(lambda), dH/dlambda] = [H_i, H_f] (independent of lambda)."""
    hi_terms, hf_terms = _hamiltonians(space, bias)
    hi, hf = _pauli_sum(hi_terms), _pauli_sum(hf_terms)
    c = _commutator(hi, hf)
    h_ad = _pauli_sum([(x, z, (1 - lam) * v) for x, z, v in hi_terms] + [(x, z, lam * v) for x, z, v in hf_terms])
    hc = _commutator(h_ad, c)
    denominator = _norm2(hc)
    return (-_norm2(c) / denominator if denominator > 1e-15 else 0.0), c


def _schedule(t: float, total: float) -> tuple[float, float]:
    """lambda(t) = sin^2(pi/2 sin^2(pi t / 2T)) and its time derivative."""
    u = math.sin(math.pi * t / (2 * total)) ** 2
    lam = math.sin(math.pi * u / 2) ** 2
    dlam = (math.pi / 2) * math.sin(math.pi * u) * (math.pi / (2 * total)) * math.sin(math.pi * t / total)
    return lam, dlam


def _initial_state(space: _Space, bias: np.ndarray) -> np.ndarray:
    """Ground state of H_i = sum_k (-X_k + b_k Z_k): a product state."""
    psi = np.ones(2 ** space.n, dtype=complex)
    for k in range(space.n):
        _, vectors = np.linalg.eigh(np.array([[bias[k], -1.0], [-1.0, -bias[k]]]))
        v0, v1 = vectors[:, 0]
        psi *= np.where(space.bits[:, k] == 1, v1, v0)
    return psi / np.linalg.norm(psi)


def bfdcqo_state(space: _Space, bias: np.ndarray, steps: int = BF_TROTTER_STEPS, total: float = BF_TOTAL_TIME) -> np.ndarray:
    psi = _initial_state(space, bias)
    dt = total / steps
    bias_diag = space.z @ bias
    for step in range(steps):
        lam, dlam = _schedule((step + 0.5) * dt, total)
        alpha, _ = cd_alpha(space, bias, lam)
        # Adiabatic part, diagonal: (1 - lambda) sum b_k Z_k + lambda H_f
        psi = psi * np.exp(-1j * dt * ((1 - lam) * bias_diag + lam * space.hf))
        # Adiabatic part, transverse field: (1 - lambda) sum -X_k
        for k in range(space.n):
            psi = _rx(psi, space, k, -dt * (1 - lam))
        # Counterdiabatic part: dlam * A, A = -2 alpha sum_k Y_k (h_k + sum_j J_kj Z_j)
        c = dt * dlam * (-2 * alpha)
        for k in range(space.n):
            psi = _cd_rotation(psi, k, c * (space.h[k] + space.zj[:, k]))
    return psi


class TopState(BaseModel):
    bits: str
    probability: float
    energy: float
    optimal: bool


class SolverRun(BaseModel):
    algorithm: str
    bits: str = Field(description="Best measured answer, qubit 0 first.")
    energy: float
    optimal: bool = Field(description="Equal to the exact optimum found by checking every answer.")
    gap_pct: float = Field(description="How far the answer is from the exact optimum, % of the energy range.")
    probability_of_best: float = Field(description="Chance one shot of the final circuit returns an optimal answer.")
    shots: int
    circuit: str
    two_qubit_gates: int
    runtime_ms: float
    history: list[float] = Field(default_factory=list, description="P(best) after each bias-field iteration.")
    top_states: list[TopState] = Field(default_factory=list, description="Most likely answers of the final circuit.")


class QuantumReport(BaseModel):
    problem: str
    qubits: int
    cost_model: str = Field(default="QUBO (1- and 2-body terms)", description="What the cost Hamiltonian contains.")
    search_space: int
    backend: str = BACKEND
    exact_energy: float
    exact_bits: str
    random_guess_probability: float
    bfdcqo: SolverRun
    qaoa: SolverRun | None = None
    verdict: str


def _bitstring(state: int, n: int) -> str:
    return "".join(str(state >> q & 1) for q in range(n))


def _gap(space: _Space, energy: float) -> float:
    spread = float(space.energies.max() - space.best_energy)
    return round(100 * (energy - space.best_energy) / spread, 2) if spread > 1e-12 else 0.0


def _top(space: _Space, probs: np.ndarray, count: int = 5) -> list[TopState]:
    return [
        TopState(
            bits=_bitstring(int(state), space.n),
            probability=round(float(probs[state]), 4),
            energy=round(float(space.energies[state]), 6),
            optimal=bool(space.optimal[state]),
        )
        for state in np.argsort(-probs)[:count]
    ]


def _sample(probs: np.ndarray, rng, shots: int) -> np.ndarray:
    probs = np.clip(probs.real, 0, None)
    return rng.choice(len(probs), size=shots, p=probs / probs.sum())


def run_bfdcqo(qubo: Qubo, seed: int = 0, space: _Space | None = None) -> tuple[int, SolverRun]:
    started = time.perf_counter()
    space = space or _Space(qubo)
    rng = np.random.default_rng(seed)
    bias = np.zeros(qubo.n)
    best_state, history, probs, stall = None, [], None, 0
    shots_per_iteration = BF_SHOTS_PER_ITERATION
    for _ in range(BF_ITERATIONS):
        probs = np.abs(bfdcqo_state(space, bias)) ** 2
        history.append(round(float(probs[space.optimal].sum()), 4))  # reported only, never used to steer
        samples = _sample(probs, rng, shots_per_iteration)
        energies = space.energies[samples]
        candidate = int(samples[np.argmin(energies)])
        if best_state is None or space.energies[candidate] < space.energies[best_state] - 1e-12:
            best_state, stall = candidate, 0
        else:
            stall += 1
            if stall >= BF_STALL:
                break
        tail = samples[np.argsort(energies)[: max(1, int(BF_CVAR * len(samples)))]]
        mean_spin = space.z[tail].mean(axis=0)
        bias = -mean_spin  # ground state of -X + b Z leans towards <Z> = -sign(b)
    energy = float(space.energies[best_state])
    two_qubit = BF_TROTTER_STEPS * (space.pairs + 2 * space.pairs)  # ZZ terms + YZ/ZY counterdiabatic terms
    return best_state, SolverRun(
        algorithm="BF-DCQO (bias-field digitized counterdiabatic quantum optimisation, 2024)",
        bits=_bitstring(best_state, qubo.n),
        energy=round(energy, 6),
        optimal=bool(space.optimal[best_state]),
        gap_pct=_gap(space, energy),
        probability_of_best=history[-1],
        shots=shots_per_iteration * len(history),
        circuit=f"{len(history)} bias-field iterations x {BF_TROTTER_STEPS} Trotter steps, no angle tuning",
        two_qubit_gates=two_qubit,
        runtime_ms=round((time.perf_counter() - started) * 1000, 1),
        history=history,
        top_states=_top(space, probs),
    )


def qaoa_state(costs: np.ndarray, params: np.ndarray, space: _Space) -> np.ndarray:
    psi = np.full(2 ** space.n, 1 / math.sqrt(2 ** space.n), dtype=complex)
    layers = len(params) // 2
    for layer in range(layers):
        gamma, beta = params[layer], params[layers + layer]
        psi = psi * np.exp(-1j * gamma * costs)
        for k in range(space.n):
            psi = _rx(psi, space, k, beta)
    return psi


def run_qaoa(qubo: Qubo, seed: int = 0, space: _Space | None = None) -> tuple[int, SolverRun]:
    started = time.perf_counter()
    space = space or _Space(qubo)
    settings = QAOA_SMALL if qubo.n <= 10 else QAOA_LARGE
    layers = settings["layers"]
    rng = np.random.default_rng(seed)
    costs = space.hf
    evaluations = 0

    def expectation(params):
        nonlocal evaluations
        evaluations += 1
        return float(np.abs(qaoa_state(costs, params, space)) ** 2 @ costs)

    starts = [np.concatenate([np.linspace(0.3, 1.0, layers), np.linspace(0.6, 0.15, layers)])]
    starts += [rng.uniform([0] * layers * 2, [math.pi] * layers + [math.pi / 2] * layers) for _ in range(settings["restarts"] - 1)]
    best = None
    for start in starts:
        result = minimize(expectation, start, method="COBYLA", options={"maxiter": settings["maxiter"], "rhobeg": 0.3})
        if best is None or result.fun < best.fun:
            best = result
    probs = np.abs(qaoa_state(costs, best.x, space)) ** 2
    samples = _sample(probs, rng, SHOTS)
    state = int(samples[np.argmin(space.energies[samples])])
    energy = float(space.energies[state])
    return state, SolverRun(
        algorithm="QAOA (quantum approximate optimisation algorithm, 2014), baseline",
        bits=_bitstring(state, qubo.n),
        energy=round(energy, 6),
        optimal=bool(space.optimal[state]),
        gap_pct=_gap(space, energy),
        probability_of_best=round(float(probs[space.optimal].sum()), 4),
        shots=SHOTS,
        circuit=f"{layers} layers, angles tuned by COBYLA ({evaluations} circuit evaluations)",
        two_qubit_gates=layers * space.pairs,
        runtime_ms=round((time.perf_counter() - started) * 1000, 1),
        top_states=_top(space, probs),
    )


QAOA_BASELINE_MAX_QUBITS = 16  # above this the tuned-angle loop takes too long to simulate


def solve(qubo: "Qubo | CostFunction", problem: str, seed: int = 0, baseline: bool = True) -> tuple[list[int], QuantumReport]:
    """Solve with BF-DCQO (answer) and QAOA (baseline); grade both exactly.
    Returns the BF-DCQO answer as a list of chosen variable indices, and the report."""
    space = _Space(qubo)
    state, bf = run_bfdcqo(qubo, seed, space)
    qaoa = run_qaoa(qubo, seed, space)[1] if baseline and qubo.n <= QAOA_BASELINE_MAX_QUBITS else None
    exact = int(np.argmin(space.energies))
    if bf.optimal and (qaoa is None or qaoa.optimal):
        verdict = (
            f"Both quantum methods found the exact optimum. BF-DCQO gives it with probability "
            f"{bf.probability_of_best:.0%} per shot"
            + (f" versus {qaoa.probability_of_best:.0%} for QAOA" if qaoa else "")
            + f" (random guess {1 / 2 ** qubo.n:.2%})."
        )
    elif bf.optimal:
        verdict = f"BF-DCQO found the exact optimum; QAOA stopped {qaoa.gap_pct:g}% short of it."
    elif qaoa is not None and qaoa.optimal:
        verdict = f"QAOA found the exact optimum; BF-DCQO stopped {bf.gap_pct:g}% short of it."
    else:
        verdict = (
            f"Neither quantum method reached the exact optimum: BF-DCQO is {bf.gap_pct:g}% short"
            + (f", QAOA {qaoa.gap_pct:g}% short." if qaoa else ".")
        )
    cost_model = (
        "QUBO (1- and 2-body terms)" if isinstance(qubo, Qubo)
        else f"Exact cost of every answer: {space.pairs} two-body and {space.higher_order_terms} higher-order (3+ qubit) Z-terms"
    )
    report = QuantumReport(
        problem=problem,
        qubits=qubo.n,
        cost_model=cost_model,
        search_space=2 ** qubo.n,
        exact_energy=round(space.best_energy, 6),
        exact_bits=_bitstring(exact, qubo.n),
        random_guess_probability=round(float(space.optimal.sum()) / 2 ** qubo.n, 6),
        bfdcqo=bf,
        qaoa=qaoa,
        verdict=verdict,
    )
    return [q for q in range(qubo.n) if state >> q & 1], report
