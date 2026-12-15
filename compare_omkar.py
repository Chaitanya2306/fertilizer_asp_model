"""
compare_omkar.py - run Patil & Fatahi Valilai's model on the fertilizer dataset and compare
==========================================================================================
His model is single-period, so it is applied to every (scenario, quarter) separately, the way his
paper solves one demand point per run. Two versions of his model are used:

  * ASP rules (model.lp): select every primary supplier (social score maximised), activate backups
    only if available primary capacity < demand, in index order b01, b02, ... until the shortfall is
    covered (backup cost minimised under his symmetry-breaking rule); each selected supplier delivers
    its full effective capacity. Computed directly from these rules, which reproduce his Table 6 exactly.
  * MILP baseline (milp_baseline.py, his code): minimise procurement cost, continuous quantities.

Adaptations needed for this dataset (his model has no such inputs):
  * partial disruption (S1): effective capacity k * r, his Extension (i), Eq. (13)
  * ESG: his aggregate thresholds, set at his ratios: SC = 0.35 x sum of primary social scores,
    EN = 0.31 x sum of primary environmental scores; he has no per-supplier minimum
  * prices per quarter; no budget and no stability limits in his model (they are only measured here)
Writes comparison.json and comparison_summary.md.
"""
import json, os, re, sys
import numpy as np
from common import read_instance, keff, policy, SCENARIOS, SCENARIO_NAMES

HERE = os.path.dirname(os.path.abspath(__file__))
OMKAR = os.environ.get("OMKAR_DIR") or next((p for p in [os.path.expanduser("~/Downloads/EAAI-main")] if os.path.isdir(p)), ".")

# --- load his MILP solver function from his own file (only the solver section, not his experiment loop)
src = open(os.path.join(OMKAR, "milp_baseline.py")).read()
src = src.split("# SECTION 3")[0]
src = src.replace("time_s        = round(elapsed, 4)\n        )",
                  "time_s        = round(elapsed, 4),\n            qp=qp.tolist(), qb=qb.tolist()\n        )")
ns = {}
exec(compile(src, "milp_baseline.py", "exec"), ns)
solve_one_scenario = ns["solve_one_scenario"]


def omkar_asp(d, s, t, SC, EN):
    """his ASP rules for one scenario-quarter: all primaries, backups in index order, full capacity"""
    P, B = d["primary"], d["backup"]
    K = {p: keff(d, s, p, t) for p in P}
    D = d["demand"][t]
    avail = sum(K.values())
    soc_all = sum(d["soc"][p] for p in P)
    need = avail < D or soc_all < SC
    chosen, tot = [], avail
    if need:
        for b in B:                                   # index order
            if tot >= D and chosen: break
            chosen.append(b); tot += d["cap"][b]
    feasible = tot >= D and soc_all + sum(d["soc"][b] for b in chosen) >= SC \
        and sum(d["env"][p] for p in P) + sum(d["env"][b] for b in chosen) >= EN
    q = {p: K[p] for p in P}; q.update({b: d["cap"][b] for b in chosen})
    return feasible, q


def omkar_milp(d, s, t, SC, EN):
    P, B = d["primary"], d["backup"]
    data = dict(cap_p=np.array([keff(d, s, p, t) for p in P], float), cost_p=np.array([d["cost"][(p, t)] for p in P], float),
                soc_p=np.array([d["soc"][p] for p in P], float), env_p=np.array([d["env"][p] for p in P], float),
                cap_b=np.array([d["cap"][b] for b in B], float), cost_b=np.array([d["cost"][(b, t)] for b in B], float),
                soc_b=np.array([d["soc"][b] for b in B], float), env_b=np.array([d["env"][b] for b in B], float),
                dis=np.zeros((len(P), 1), int))
    r = solve_one_scenario(data, d["demand"][t], SC, EN, 0)
    if not r["feasible"]: return False, {}
    q = {p: v for p, v in zip(P, r["qp"])}; q.update({b: v for b, v in zip(B, r["qb"])})
    return True, q


def measure(d, s, plans):
    """plans: {t: (feasible, q)} -> metrics against the fertilizer distributor's requirements"""
    T, P, B = d["periods"], d["primary"], d["backup"]
    elig = lambda i: d["env"][i] >= d["emin"] and d["soc"][i] >= d["gmin"]
    per = []
    for t in T:
        f, q = plans[t]
        used = {i for i, v in q.items() if v > 1e-6}
        supply = sum(q.values()); cost = sum(d["cost"][(i, t)] * v for i, v in q.items())
        per.append(dict(t=t, feasible=f, supply=round(supply), oversupply_pct=round(100 * (supply / d["demand"][t] - 1), 1),
                        backups=sum(1 for b in B if b in used), primaries=sum(1 for p in P if p in used),
                        ineligible_used=sum(1 for i in used if not elig(i)), cost=round(cost),
                        budget_use=round(100 * cost / d["budget"][t], 1), BC=int(cost <= d["budget"][t])))
    used = {t: {i for i, v in plans[t][1].items() if v > 1e-6} for t in T}
    SS = sum(1 for p in P for t in T[1:] if (p in used[t]) != (p in used[t - 1]))
    OAV = round(sum(abs(plans[t][1].get(i, 0) - plans[t - 1][1].get(i, 0)) for i in P + B for t in T[1:]))
    total_cost = sum(p["cost"] for p in per)
    return dict(feasible_all=all(p["feasible"] for p in per), per_period=per, SS=SS, OAV=OAV, total_cost=total_cost,
                budget_ok_all=all(p["BC"] for p in per))


def run(n):
    d = read_instance(os.path.join(HERE, f"instance_{n}.lp"))
    SC = round(0.35 * sum(d["soc"][p] for p in d["primary"])); EN = round(0.31 * sum(d["env"][p] for p in d["primary"]))
    out = dict(scale=n, SC=SC, EN=EN, policy=policy(d), cases=[])
    for s in SCENARIOS:
        asp = measure(d, s, {t: omkar_asp(d, s, t, SC, EN) for t in d["periods"]})
        mil = measure(d, s, {t: omkar_milp(d, s, t, SC, EN) for t in d["periods"]})
        out["cases"].append(dict(scenario=s, name=SCENARIO_NAMES[s], omkar_asp=asp, omkar_milp=mil))
        print(f"{n:>5} {SCENARIO_NAMES[s]:<16} | ASP-rules: F={int(asp['feasible_all'])} backups={[p['backups'] for p in asp['per_period']]} "
              f"over-supply%={[p['oversupply_pct'] for p in asp['per_period']]} budget%={[p['budget_use'] for p in asp['per_period']]} "
              f"inelig={max(p['ineligible_used'] for p in asp['per_period'])} SS={asp['SS']} | MILP: F={int(mil['feasible_all'])} "
              f"backups={[p['backups'] for p in mil['per_period']]} budget%={[p['budget_use'] for p in mil['per_period']]} "
              f"inelig={max(p['ineligible_used'] for p in mil['per_period'])} SS={mil['SS']} OAV={mil['OAV']}", flush=True)
    return out


if __name__ == "__main__":
    scales = [int(x) for x in sys.argv[1:]] or [100, 500, 1000]
    res = [run(n) for n in scales]
    json.dump(res, open(os.path.join(HERE, "comparison.json"), "w"), indent=1, default=str)
