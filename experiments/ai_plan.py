"""The project's AI provider answers the same problem, from the same numbers.

The AI sees the effect of every decision and of every pair, exactly what the
qubits encode. It never sees the exact answer. Its plan is graded by the same
function as the quantum answers.
"""

import json
import re
import time

from config.settings import generate_text, get_configured_model, provider_label
from experiments.problems import GOAL_INFO, Problem
from experiments.quantum import grade_bits, now

INSTRUCTIONS = (
    "You choose a set of yes/no decisions for a telecom network. Total score = sum of 'alone' of the chosen decisions "
    "plus 'pair' of every pair where both are chosen. Find the set with the highest total score. "
    'Answer with JSON only: {"chosen": [numbers], "reason": "one short sentence"}. An empty list is allowed.'
)


def prompt(problem: Problem) -> str:
    q = problem.qubo
    digits = 2 if problem.goal == "kpi" else 4  # enough digits to find the best answer
    pairs = {f"{i}+{j}": round(-float(q.quadratic[i, j]), digits) for i in range(q.n) for j in range(i + 1, q.n)
             if abs(q.quadratic[i, j]) >= 10 ** -digits / 2}
    info = GOAL_INFO[problem.goal]
    return json.dumps({
        "task": info["problem"], "constraints": info["constraints"],
        "decisions": [{"number": v["qubit"], "what": v["label"], "alone": round(-float(q.linear[v["qubit"]]), digits)} for v in problem.variables],
        "pair": pairs,
    }, ensure_ascii=False)


def parse(text: str, n: int) -> list[int]:
    answer = json.loads(re.search(r"\{.*\}", text, re.S)[0])["chosen"]
    if not isinstance(answer, list) or any(isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < n for i in answer):
        raise ValueError(f"The AI answered with unknown decisions: {answer}")
    return [1 if i in answer else 0 for i in range(n)]


def ask(problem: Problem) -> dict:
    started = time.perf_counter()
    text = generate_text(prompt(problem), INSTRUCTIONS, max_output_tokens=800)
    bits = parse(text, problem.qubits)
    return {"source": "language model", "provider": provider_label(), "model": get_configured_model(), "asked_at": now(),
            "runtime_ms": round(1000 * (time.perf_counter() - started), 1), "raw_answer": text, **grade_bits(problem, bits)}
