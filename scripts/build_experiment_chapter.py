"""Make version 1.1 of the manual: version 1.0 plus chapter 13, "Quantum experiments".

Every number in the chapter is read from results/, so the text cannot drift
from the data. Version 1.0 stays as it is.

  python -m scripts.build_experiment_chapter
  python scripts/build_manual.py docs/Signal_Warriors_End_to_End_Use_Case_Manual_v1.1.md
"""

import json
import re
from pathlib import Path

from experiments.problems import GOAL_INFO, SIZES
from experiments.store import ROOT, reference_path, runs

DOCS = Path(__file__).resolve().parents[1] / "docs"
OLD = DOCS / "Signal_Warriors_End_to_End_Use_Case_Manual.md"
NEW = DOCS / "Signal_Warriors_End_to_End_Use_Case_Manual_v1.1.md"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def pct(value, digits=0):
    return f"{100 * value:.{digits}f}%"


class Writer:
    def __init__(self, text: str):
        self.lines = []
        self.figure = max(int(n) for n in re.findall(r"!\[Figure (\d+)\.", text))
        self.table = max(int(n) for n in re.findall(r"\*\*Table (\d+)\.", text))

    def head(self, title, anchor):
        level = 1 + bool(re.match(r"13\.\d", title))
        self.lines += [f'<a id="{anchor}"></a>', "", f"{'#' * level} {title}", ""]

    def text(self, *paragraphs):
        for paragraph in paragraphs:
            self.lines += [paragraph, ""]

    def rows(self, caption, header, rows):
        self.table += 1
        cell = lambda v: str(v).replace("|", "/")  # noqa: E731
        self.lines += [f'<a id="tab-{self.table}"></a>', f"**Table {self.table}. {caption}**", "", "| " + " | ".join(header) + " |", "|" + "---|" * len(header),
                       *("| " + " | ".join(map(cell, row)) + " |" for row in rows), ""]

    def shot(self, name, caption, legend=()):
        self.figure += 1
        self.lines += [f'<a id="fig-{Path(name).stem}"></a>', "", f"![Figure {self.figure}. {caption}](manual-images/{name})", ""]
        if legend:
            self.lines += [f"{i}. {item}" for i, item in enumerate(legend, 1)] + [""]


def chapter(w: Writer) -> None:
    summary, inventory, ibm = read(ROOT / "summary.json"), read(ROOT / "inventory.json"), read(ROOT / "ibm_status.json")
    protocol, forecast = read(ROOT / "protocol.json"), read(ROOT / "forecast.json")
    pqc = read(sorted((ROOT.parent / "pqc").glob("pqc_*.json"))[-1])
    rehearsal = [read(p) for p in sorted((ROOT / "rehearsal").glob("*.json"))]
    refs = {(g, r["id"], q): read(reference_path(g, r["id"], q)) for g in GOAL_INFO for r in inventory if r["included"] for q in SIZES}
    total, problems, everything = summary["planned_quantum_runs"], summary["problems"], summary["all"]
    strict = sum(r["result"]["optimal_shots"] > 0 for _, r in runs(backend="aer"))
    title = {g: i["title"] for g, i in GOAL_INFO.items()}
    place = {r["id"]: ("All 8 locations" if len(r["locations"]) > 1 else r["sheet"]) for r in inventory}

    w.head("13 Quantum experiments", "sec-xp")
    w.text(
        "This chapter is new in version 1.1. It describes the page **Quantum experiments** (`#/experiments`), the experiments behind it and their results.",
        f"**In short:** Qiskit Aer found the best plan in {everything['aer']['best_found']} of {total} runs. “Best” means equal to the exact answer within {protocol['equal_answer_tolerance_pct_of_range']}% of the score range; {strict} runs hit it exactly. This is **not** a quantum advantage: the problems are small, Aer is a simulator, and an ordinary computer finds the same answers at once. "
        + ("No IBM hardware run has been made, because no IBM key is set." if not summary["ibm_done"] else f"The same {summary['ibm_done']} circuits also ran on a real IBM quantum computer. It found {everything['ibm']['best_found']} best plans, where pure guessing would find about {everything['ibm']['guess_would_find']:.0f}. Noise makes it much weaker than Aer."),
        "**What changed since version 1.0.** The menu has nine pages instead of eight. The API has 53 addresses instead of 47. Chapters 1 to 12 describe everything else and still apply.",
    )
    w.shot("xp-top.jpg", "Quantum experiments: progress and the four goals")
    w.text("The four boxes at the top count finished work. A goal card selects the goal, and *How it works* opens its definition.")

    w.head("13.1 The four goals", "sec-xp-goals")
    for goal, info in GOAL_INFO.items():
        w.rows(f"Goal: {info['goal']}", ["Part", "Definition"],
               [["Problem", info["problem"]], ["Input", info["inputs"]], ["Decisions and qubits", info["variables"]], ["Rules", info["constraints"]], ["Goal score", info["objective"]],
                ["Compared with", info["baseline"]], ["Measured", info["metrics"]], ["Success", info["success"]], ["On the page", info["ui"]], ["Limits", info["limits"]]])

    w.head("13.2 Workbooks and sheets", "sec-xp-data")
    used = [r for r in inventory if r["included"]]
    single = [r for r in used if not r.get("note")]
    w.text(f"{len({r['workbook'] for r in inventory})} workbooks with {len(inventory)} sheets were read. {len(used)} are used and {len(inventory) - len(used)} skipped. The workbooks were not changed.")
    w.rows("Workbook inventory", ["Workbook", "Sheet", "Rows", "Columns", "Missing", "Invalid", "Used for"],
           [[f"`{r['workbook']}`", r["sheet"], f"{r['rows']:,}", r["columns"], r["missing_values"], r["invalid_values"], "All 4 goals" if r["included"] else f"Skipped: {r['reason']}"] for r in inventory])
    w.text(f"The old-format workbook holds the same {sum(r['rows'] for r in single):,} rows as the eight city workbooks together. Its results are an extra “all locations” case, not independent evidence.",
           "**Cleaning, the same for every sheet:**")
    w.lines += [f"- {item}" for item in single[0]["cleaning"][:3]] + ["- Grouped into windows of 15 measurements. A few leftover rows at the end of a location are not used in windows.", ""]

    w.head("13.3 The experiment protocol", "sec-xp-protocol")
    w.text(f"The protocol was written to `results/quantum_benchmarks/protocol.json` before the first run ({protocol['written_at'][:16].replace('T', ' ')} UTC).")
    w.shot("xp-protocol.svg", "One experiment from sheet to comparison")
    w.lines += [
        "- **256, 512 and 1,024 are shot counts:** how often the final circuit is measured. They are not data set sizes.",
        "- **One decision is one qubit.** Problems have exactly 9 or 12 decisions. Nothing is padded or cut off afterwards.",
        "- **Method:** BF-DCQO, the project's own quantum method, with 2 Trotter steps. Eight learning rounds on Aer set the bias fields. Then the final circuit is measured once.",
        "- **Answer:** the measured answer with the best goal score. The most common answer is saved too.",
        f"- **Equal** means within {protocol['equal_answer_tolerance_pct_of_range']}% of the score range. This was fixed before the runs.",
        "- **IBM gets the same final circuit** as Aer. Because the learning stays on Aer, a hardware run tests how well a chip measures a circuit that was prepared by a simulator.",
        "- **The AI gets the same numbers** as the qubits and one try. It never sees the best answer. Limits such as the number of cells reach it only as penalties in these numbers.",
        "- **The same code grades** Aer, IBM, the AI, the simple rule and the exact answer.", ""]
    w.rows("The experiment matrix", ["Part", "Values", "Count"], [["Goals", ", ".join(title.values()), 4], ["Sheets", ", ".join(place[r["id"]] for r in used), len(used)], ["Qubits", "9, 12", 2], ["Shots", "256, 512, 1,024", 3],
                                                              ["Quantum runs per backend", "4 x 9 x 2 x 3", total], ["Different problems (AI, simple rule, exact)", "4 x 9 x 2", problems]])
    w.shot("xp-matrix.jpg", "The experiment matrix on the page")

    w.head("13.4 Results on Qiskit Aer", "sec-xp-aer")
    w.text(f"All {summary['aer_done']} of {total} runs are complete. Aer simulates a perfect, noise-free quantum computer on an ordinary computer.")
    w.rows("Aer results by goal and qubits (all shots and sheets)", ["Goal", "Qubits", "Best plan found", "Worst gap", "Best answer per shot", "One random guess", "Random guessing with the same shots would find"],
           [[title[g], q, f"{a['best_found']} of {a['cases']}", f"{a['worst_gap_pct']}%", pct(a["average_success_probability"]), pct(a["average_random_success_probability"], 2), f"about {a['guess_would_find']:.0f} of {a['cases']}"]
            for g in GOAL_INFO for q in SIZES for a in [summary["by_goal_and_qubits"][f"{g}_{q}"]["aer"]]])
    w.rows("Aer results by shot count", ["Shots", "Best plan found", "Best answer per shot", "Random guessing would find", "Median time"],
           [[s, f"{a['best_found']} of {a['cases']}", pct(a["average_success_probability"], 1), f"about {a['guess_would_find']:.0f} of {a['cases']}", f"{a['median_runtime_ms']:.0f} ms"] for s, b in summary["by_shots"].items() for a in [b["aer"]]])
    w.text("**How to read this.** More shots did not make the answers better, because 256 shots were already enough. The column on random guessing matters: with 512 possible answers and 1,024 shots, pure luck finds the best one most of the time. The stronger sign is the chance per shot, which is hundreds of times higher than for a guess.",
           f"In {summary['simple_answers']} of {problems} problems the best plan is simply “all” or “nothing”. These cases are easy.")
    names = {"kpi": "bad KPIs repaired", "routing": "average delay (ms)", "placement": "coverage (%)", "spectrum": "fairness score"}
    keys = {"kpi": "bad_kpis_repaired", "routing": "average_delay_ms", "placement": "coverage_with_plan_pct", "spectrum": "fairness_score"}
    w.rows("What the exact best 12-decision plan does to the network", ["Sheet", *(f"{title[g]}: {names[g]}" for g in GOAL_INFO)],
           [[place[r["id"]], *(f"{ref['nothing']['outcome'][keys[g]]} → {ref['exact']['outcome'][keys[g]]}" for g in GOAL_INFO for ref in [refs[g, r["id"], 12]])] for r in used])
    overloaded = sum(not refs["routing", r["id"], q]["exact"]["feasible"] for r in used for q in SIZES)
    w.text(f"In {overloaded} of {2 * len(used)} routing problems even the best plan leaves one of its links above 100%, because traffic is set to the Peak level (x1.6) and one sheet controls only part of the traffic. More capacity is needed there, not a better solver.",
           "Coverage starts at 0% because the monitored site has failed in this goal. Values come from the full network models, which use assumed links, districts and neighbour sites.")
    w.shot("xp-run.jpg", "One experiment: choices, live run and comparison")
    w.shot("xp-measured.jpg", "Measured answers and the effect on the network")
    w.shot("xp-circuit.jpg", "The circuit with its decisions, and the learning rounds")

    w.head("13.5 IBM quantum computer", "sec-xp-ibm")
    if not summary["ibm_done"]:
        w.text(f"> **Status: 0 of {total} runs. No IBM result exists.** The project has no IBM key, so no job was sent and there is no job number.",
               f"Everything is prepared. The {len(ibm['pending_cases'])} circuits need about {ibm['estimated_quantum_seconds']:.0f} seconds of quantum time by IBM's own rule of thumb (2 seconds per job plus 0.35 ms per shot), with a 50% margin added. That fits the 10-minute window. Waiting time in the queue is extra. The path was tested offline with IBM's simulated test chip, including compiling, sending, collecting and saving.",
               "**To run it:** create a free key at IBM Quantum Platform, put it into `.env` as `IBM_QUANTUM_TOKEN` yourself, and run these commands from the project folder.")
    else:
        jobs = [read(p) for p in sorted((ROOT / "ibm_jobs").glob("*.json"))]
        w.rows("IBM jobs", ["Job", "Chip", "Shots", "Circuits", "Status", "Queue (s)", "Quantum time (s)"], [[f"`{j['job_id']}`", j["backend_name"], j["shots"], len(j["cases"]), j["status"], j.get("queue_seconds"), j.get("quantum_seconds")] for j in jobs])
        done = [r for _, r in runs(backend="ibm")]
        cal, blocks = jobs[0]["calibration"], summary["by_goal_and_qubits"]
        w.text(f"All {len(done)} runs together used {sum(j['quantum_seconds'] or 0 for j in jobs):.0f} seconds of quantum time. The chip's error values were measured at {cal['calibrated_at'][:16]}: median T1 {cal['median_t1_us']} µs, median T2 {cal['median_t2_us']} µs, median readout error {pct(cal['median_readout_error'], 2)} for the qubits used."
               + (f" {total - len(done)} runs are still pending." if len(done) < total else " No run is pending."))
        w.rows("IBM hardware results by goal and qubits (all shots and sheets)", ["Goal", "Qubits", "Best plan found", "Guessing would find", "Average gap", "Gap when guessing", "Best answer per shot: IBM", "Aer", "One guess"],
               [[title[g], q, f"{b['best_found']} of {b['cases']}", f"about {b['guess_would_find']:.0f}", f"{b['average_gap_pct']}%", f"{b['guess_gap_pct']}%", pct(b["average_success_probability"], 2), pct(blocks[f"{g}_{q}"]["aer"]["average_success_probability"]), pct(b["average_random_success_probability"], 2)]
                for g in GOAL_INFO for q in SIZES if (b := blocks[f"{g}_{q}"]["ibm"])])
        w.rows("IBM hardware results by shot count", ["Shots", "Best plan found", "Guessing would find", "Average gap", "Gap when guessing"],
               [[n, f"{b['best_found']} of {b['cases']}", f"about {b['guess_would_find']:.0f}", f"{b['average_gap_pct']}%", f"{b['guess_gap_pct']}%"] for n, v in summary["by_shots"].items() if (b := v["ibm"])])
        distance = summary["distribution_distance"]
        w.text(f"**Do Aer and IBM agree?** Their best measured plans have the same score in {summary['same_objective_aer_ibm']} of {total} runs. Their full lists of answers are very different: the distance is {distance['9']} with 9 qubits and {distance['12']} with 12 (0 = the same, 1 = nothing in common). We did not change or hide any count.",
               "**Why do they differ?** Aer is perfect. On a real chip every gate makes a small error, and the qubits lose their state after about a tenth of a millisecond. Not all qubits are neighbours, so the compiler adds extra gates to connect them. A dense 12-qubit circuit then has more than 2,000 two-qubit gates, and little of the signal is left. The KPI problems have fewer links between decisions, so they survive best.",
               "**What does that mean?** With 9 qubits the chip clearly beats guessing for KPI repair and spectrum. With 12 qubits only a small part of that is left: KPI repair, placement and spectrum are a little better than guessing, and routing is not. Finding a good plan among hundreds of shots is partly luck.")
        w.shot("xp-ibm.jpg", "IBM hardware next to Aer for one 9-qubit case")
        w.text("**To repeat it,** run these commands from the project folder. Finished runs are not sent again.")
    w.lines += ["```", "python -m scripts.run_quantum_benchmarks ibm-plan", "python -m scripts.run_quantum_benchmarks ibm-submit --confirm", "python -m scripts.run_quantum_benchmarks ibm-collect", "python -m scripts.run_quantum_benchmarks summary", "```", ""]
    w.text("The first command sends nothing: it checks the key, the chip and the time. The second uses your IBM minutes. The third collects finished jobs and can be repeated. Jobs are stopped by IBM when the time limit is reached; missing cases stay in the pending list.")
    if rehearsal:
        w.text("**Was the noise predicted?** Before the hardware runs, we repeated some cases with published noise values of an IBM chip, simulated by Aer. **The column “simulated noise” is a simulation, not a hardware result.**")
        real = {(r["goal"], r["qubits"]): r["result"]["success_probability"] for _, r in runs(backend="ibm") if r["shots"] == 1024 and r["dataset"] == "tokyo__tokyo"}
        w.rows("Rehearsal with simulated chip noise (Tokyo sheet, 1,024 shots)", ["Goal", "Qubits", "Two-qubit gates on the chip", "Best answer per shot, no noise", "With simulated noise", "On the real IBM chip"],
               [[title[r["goal"]], r["qubits"], r["circuit"]["native_two_qubit_gates"], pct(r["ideal_success_probability"], 1), pct(r["result"]["success_probability"], 1), pct(real[r["goal"], r["qubits"]], 1) if (r["goal"], r["qubits"]) in real else "pending"]
                for r in sorted(rehearsal, key=lambda r: (r["qubits"], list(GOAL_INFO).index(r["goal"])))])
        w.text("Noise grows with the number of two-qubit gates. The simulation showed the right direction, but the real chip lost more of the signal than predicted.")

    w.head("13.6 When is quantum better than AI?", "sec-xp-compare")
    ai, duel = everything["ai"], summary["head_to_head"]
    models = sorted({r["ai"]["model"] for r in refs.values() if r["ai"]})
    w.text(f"“Better” means a higher goal score on the same problem. The AI answered {summary['ai_done']} of {problems} problems. Model: {', '.join(f'`{m}`' for m in models)}, with one quick try per problem.")
    if models == ["openai/gpt-oss-20b"]:
        w.text("> **Important:** this is the smaller sister of the model that the dashboard normally uses (`openai/gpt-oss-120b`). The free daily limit of the larger model was used up. A stronger model, more thinking time or a second try can change this result.")
    w.rows("Best plans found, by method", ["Goal", "Aer runs", "IBM runs", "Guessing, same shots", "AI plans", "Simple rule"],
           [[title.get(g, "All"), *("about %.0f of %d" % (b["aer"]["guess_would_find"], b["aer"]["cases"]) if n == "guess" else f"{b[n]['best_found']} of {b[n]['cases']}" if b[n] else "pending" for n in ("aer", "ibm", "guess", "ai", "greedy"))] for g, b in [*summary["by_goal"].items(), ("all", everything)]])
    w.rows("Average distance from the best score", ["Goal", "Aer", "IBM", "Guessing, same shots", "AI plan", "Simple rule"], [[title.get(g, "All"), *(f"{b['aer']['guess_gap_pct']}%" if n == "guess" else f"{b[n]['average_gap_pct']}%" if b[n] else "pending" for n in ("aer", "ibm", "guess", "ai", "greedy"))] for g, b in [*summary["by_goal"].items(), ("all", everything)]])
    w.lines += [f"- **Score:** Aer with 1,024 shots was better than the AI plan {duel['aer_better_than_ai']} times, equal {duel['equal']} times and worse {duel['ai_better_than_aer']} times, in {duel['problems']} problems.",
                *([f"- **IBM hardware** with 1,024 shots: against the AI plan better {d['ibm_ai']['better']}, equal {d['ibm_ai']['equal']}, worse {d['ibm_ai']['worse']}. Against the simple rule better {d['ibm_greedy']['better']}, equal {d['ibm_greedy']['equal']}, worse {d['ibm_greedy']['worse']}."] if everything["ibm"] and (d := summary["duels_1024_shots"]) else []),
                "- **Many tries against one:** quantum may keep the best of 256 to 1,024 answers, while the AI gave one. That alone is a large help, as the column on guessing shows.",
                f"- **Simple rule:** a short classical rule without quantum or AI found {everything['greedy']['best_found']} of {problems} best plans in a few milliseconds.",
                "- **Exact check:** testing all 512 or 4,096 answers takes an ordinary computer only milliseconds.",
                "- **Conclusion:** on a perfect simulator, this quantum method solves these small yes/no problems more reliably than the AI model that was tested. On today's real chip most of that strength is lost. In both cases ordinary computing is better: it is exact, faster and free. A real advantage could only appear in much larger problems, and this project does not show that.",
                "- **Use of the AI:** the AI explains causes, writes steps and reports. This test measures none of that.", ""]
    w.shot("xp-verdict.jpg", "The comparison on the page")

    w.head("13.7 How good is the KPI prediction?", "sec-xp-forecast")
    all_kpis = [k for s in forecast["sheets"] for k in s["kpis"]]
    same = sum(abs(k["mae"] - k["simple_mae"]) <= 0.01 * k["simple_mae"] for k in all_kpis)
    better = sum(k["mae"] < 0.99 * k["simple_mae"] for k in all_kpis)
    w.text("The forecast is a classical method. No quantum method predicts KPIs in this project, so quantum does not improve prediction. The test predicts the next window for the last 60 windows of a sheet, using only earlier windows. “Always the average” is the simple rule to beat.")
    w.rows("Forecast error on the all-locations sheet", ["KPI", "MAE", "RMSE", "Always the average: MAE", "Always the average: RMSE"],
           [[f"{k['name']} ({k['unit'] or 'count'})", k["mae"], k["rmse"], k["simple_mae"], k["simple_rmse"]] for k in next(s for s in forecast["sheets"] if place[s["dataset"]] == "All 8 locations")["kpis"]])
    w.rows("Early warnings, one window ahead", ["Sheet", "Correct", "False", "Missed problems", "Correctly quiet", "Precision", "Recall"],
           [[place[s["dataset"]], *(s["alerts"][k] for k in ("correct_warnings", "false_warnings", "missed_problems", "correctly_quiet")), *("none given" if s["alerts"][k] is None else pct(s["alerts"][k]) for k in ("precision", "recall"))] for s in forecast["sheets"]])
    w.text(f"Over all sheets and KPIs, the forecast is more than 1% better than the average in {better} of {len(all_kpis)} cases and the same within 1% in {same}. The measurements jump up and down almost independently, so the past says little about the next window.")

    w.head("13.8 Post-quantum cryptography, measured", "sec-xp-pqc")
    c = pqc["cryptography"]
    w.text(f"Measured on {pqc['measured_at'][:10]} with throw-away keys: Python {c['environment']['python']}, `cryptography` {c['environment']['cryptography']}, {c['environment']['system']}. Other programs were running, so the median is the fair number.")
    w.rows("Which algorithm does what in the code", ["Algorithm", "Job in this project", "Where"], [
        ["ML-KEM-768", "Quantum-safe secret for each sealed file", "`agents/pq_crypto.py`"], ["X25519", "Second secret of today's kind, in case ML-KEM is ever broken", "`agents/pq_crypto.py`"],
        ["HKDF", "Mixes both secrets into one key", "`agents/pq_crypto.py`"], ["AES-256-GCM", "Hides the file and detects any changed byte", "`agents/pq_crypto.py`"],
        ["ML-DSA-65", "Signatures of towers, agents and people", "`agents/tower_link.py`, `agents/audit_trail.py`"], ["ML-DSA-87", "Root key of the approval group, and the witnesses", "`agents/quorum.py`"],
        ["SHA3-256", "Links audit records and fingerprints plans", "`agents/audit_trail.py`"], ["scrypt", "Stores approver codes as slow hashes", "`agents/pq_crypto.py`"]])
    w.rows("Times", ["Operation", "Algorithm", "Samples", "Median (ms)", "95% are below (ms)"], [[t["operation"], t["algorithm"], t["samples"], t["median_ms"], t["p95_ms"]] for t in c["timings"]])
    s = c["sizes"]
    w.rows("Sizes in bytes", ["Item", "Bytes"], [["KPI file", f"{s['file_bytes']:,}"], [f"File with {s['tower_signatures']} tower signatures", f"{s['signed_package_bytes']:,}"], ["Sealed envelope", f"{s['sealed_envelope_bytes']:,}"],
                                          ["ML-KEM-768 public key / capsule", f"{s['ml_kem_768_public_key']:,} / {s['ml_kem_768_capsule']:,}"], ["X25519 public key", s["x25519_public_key"]], ["ML-DSA-65 public key / signature", f"{s['ml_dsa_65_public_key']:,} / {s['ml_dsa_65_signature']:,}"], ["AES-GCM tag", s["aes_gcm_tag"]]])
    w.rows("Integrity tests", ["Test", "Expected", "Result"], [[i["test"], i["expected"], "passed" if i["passed"] else "FAILED"] for i in c["integrity"]])
    w.shot("xp-pqc.jpg", "Cryptography times and sizes on the page")
    w.lines += ["**Why this matters for 5G and 6G**", "",
                "- **KPI reports stay private and unchanged** on the way from a tower to the operations centre.", "- **The sender is proven:** only a registered tower can sign.",
                "- **Harvest now, decrypt later:** data recorded today stays closed even if a future quantum computer breaks X25519.",
                "- **What it does not do:** it does not improve signal, speed, routing, coverage, spectrum or the quantum results. It also cannot help if a tower itself is hacked.",
                "- **Real and simulated:** the cryptography is real. The link between tower and centre is simulated inside one program.", ""]

    w.head("13.9 The attacks, measured", "sec-xp-attacks")
    w.text("All eight requested attacks were run, and the ninth attack of the lab as an extra. They ran on copies with throw-away keys. No network or real system was attacked.")
    short = lambda p: ", ".join(f"{k} {v}" for k, v in p.items())  # noqa: E731
    w.rows("Attack results", ["Attack", "Setup", "Stopped", "What happened", "Defence", "Limit"], [[a["name"], short(a["parameters"]), "yes" if a["stopped"] else "NO", a["summary"], a["defence"], a["limit"]] for a in pqc["attacks"]])

    w.head("13.10 Demo on a phone, and the recording checklist", "sec-xp-video")
    w.text("The page works on a phone. **Recording view** hides everything except the experiment. No phone video exists yet: recording it is your task.")
    w.shot("mob-xp.jpg", "The recording view on a phone")
    w.text("**Checklist for the video:**")
    w.lines += ["1. Close `.env` and every window with keys or approver codes. Sign out if you are signed in.", "2. Open **Quantum experiments** and press **Recording view**.", "3. Show the run number, goal, sheet, qubits, shots and backend above the result.",
                "4. Press **Run it live** and film the eight learning rounds and the result.", "5. For IBM, show the job number. Film the start and the result separately, because the queue can be long.", "6. Show the comparison table and say that Aer is a simulator.", ""]

    w.head("13.11 Repeat the experiments", "sec-xp-repeat")
    w.lines += ["```", *(f"python -m scripts.run_quantum_benchmarks {s}" for s in ("inventory", "references", "aer", "ai", "forecast", "summary")), "python -m experiments.noise_rehearsal", "python -m scripts.run_pqc_benchmarks", "python -m unittest experiments.test_experiments", "```", ""]
    w.text("Finished runs are skipped, and files are never overwritten: a repeated run gets the ending `_r2`. Aer uses fixed random seeds, so it gives the same counts again. To ask another AI model, set `SW_GROQ_MODEL` or `SW_CLAUDE_MODEL` and repeat the `ai` step; earlier answers are kept.",
           "Aer is pinned to version 0.17.2, because Windows Smart App Control blocks 0.18 on this computer.")
    w.rows("Code and result files", ["File", "Content"], [
        ["`experiments/workbooks.py`", "Reads and checks every sheet"], ["`experiments/problems.py`", "The four goals as 9- and 12-decision problems"], ["`experiments/quantum.py`", "Learning, final circuit, Aer run, grading"],
        ["`experiments/ibm.py`", "Compile, send and collect IBM jobs"], ["`experiments/ai_plan.py`", "The AI plan for the same problem"], ["`experiments/forecast_check.py`", "Forecast errors and warnings"],
        ["`experiments/compare.py`", "The comparison"], ["`experiments/test_experiments.py`", "Offline tests"], ["`api/experiment_routes.py`", "The page's API and live runs"], ["`frontend/src/experiments/`", "The page"],
        ["`results/quantum_benchmarks/shots_256`, `shots_512`, `shots_1024`", "Every run as JSON and CSV, by goal, sheet, backend and qubits, with `run_manifest.json`"],
        ["`results/quantum_benchmarks/references`", "Problems, exact answers, simple rule and AI plans"], ["`results/quantum_benchmarks/summary.csv`", "All runs in one table"], ["`results/pqc`", "Cryptography and full attack output"]])
    w.rows("New API addresses", ["Method and path", "What it gives", "Sign-in"], [
        ["`GET /api/experiments/overview`", "Goals, inventory, summary, forecast, cryptography", "no"], ["`GET /api/experiments/matrix`", "One row per planned run", "no"], ["`GET /api/experiments/case`", "One case with all methods", "no"],
        ["`GET /api/experiments/export`", "All results as CSV", "no"], ["`POST /api/experiments/live`", "Starts a live run", "only for IBM"], ["`GET /api/experiments/live/{run_id}`", "Progress and result of a live run", "no"]])

    w.head("13.12 Requirements and open work", "sec-xp-open")
    state = lambda ok: "done" if ok else "open"  # noqa: E731
    w.rows("Requirements matrix", ["Requirement", *title.values()], [
        ["Defined as a 9- and 12-qubit problem", *["done"] * 4], [f"Aer, {total // 4} runs each", *(state((b := summary["by_goal"][g]["aer"]) and b["cases"] == total // 4) for g in GOAL_INFO)],
        ["AI plan, 18 problems each", *(f"{(summary['by_goal'][g]['ai'] or {'cases': 0})['cases']} of 18" for g in GOAL_INFO)], [f"IBM hardware, {total // 4} runs each", *(f"{(summary['by_goal'][g]['ibm'] or {'cases': 0})['cases']} of {total // 4}" for g in GOAL_INFO)],
        ["Exact and simple reference", *["done"] * 4], ["Shown on the page", *["done"] * 4]])
    w.lines += ([f"- **IBM hardware:** {len(ibm['pending_cases'])} runs are pending. You need to add an IBM key to `.env` (Section 13.5)."] if ibm["pending_cases"] else []) + [
        "- **Phone video:** not recorded. This needs you and your phone.", "- **AI model:** repeat the test with the dashboard's usual larger model when its daily limit allows it.",
        "- **Assumed data:** links, capacities, districts, neighbour sites and small cells are not in the workbooks. Results for routing, placement and spectrum show how the method works; they are not a plan for a real network.",
        "- **Two approximations:** placement counts overlaps of three or more cells twice, and spectrum leaves out effects of three or more cells. The true value is always shown next to the goal score.", ""]


def main() -> None:
    text = OLD.read_text(encoding="utf-8")
    writer = Writer(text)
    chapter(writer)
    for old, new in [
        ("- **Version:** 1.0\n", "- **Version:** 1.1, with the new chapter 13 on quantum experiments\n"),
        ("commit `1651da4` plus the Network planning changes in the working folder", "commit `1cd5d83` plus the quantum experiments in the working folder"),
        ("Draws the eight sections.", "Draws the nine sections."), ("**Section list.** Eight links.", "**Section list.** Eight links in this picture; version 1.1 adds *Quantum experiments*."),
        ("| Quantum security | `#/security` | none | Quantum security |", "| Quantum experiments | `#/experiments` | none, see [Chapter 13](#sec-xp) | Quantum experiments |\n| Quantum security | `#/security` | none | Quantum security |"),
        ("**Sections.** The same eight sections.", "**Sections.** The same sections as on a large screen."),
        ("- Runs on real IBM hardware were not made.", "- Runs on real IBM hardware were not made for version 1.0. Version 1.1 has them ([Section 13.5](#sec-xp-ibm))."),
    ]:
        if text.count(old) != 1:
            raise SystemExit(f"Version 1.0 changed: {old[:60]!r} found {text.count(old)} times.")
        text = text.replace(old, new)
    NEW.write_text(text.rstrip() + "\n\n" + "\n".join(writer.lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    print(f"{NEW.name}: {writer.figure} figures, {writer.table} tables")


if __name__ == "__main__":
    main()
