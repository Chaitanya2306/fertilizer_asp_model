"""
milp_check.py - independent verification model (Section 3.3.4)
================================================================
The same requirements as model.lp, written as a mixed-integer feasibility model and solved
with HiGHS (scipy.optimize.milp) using a ZERO objective: the solver only looks for a
configuration that satisfies every requirement, exactly like the ASP model looks for an
answer set. Used to cross-check the clingo results and to run without clingo.

    python3 milp_check.py            # all scales, writes results_milp.json
"""
import json, os, sys, time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix
from common import (read_instance, keff, policy, SCENARIOS, SCENARIO_NAMES, RULES, LOTS, DELTA)

HERE = os.path.dirname(os.path.abspath(__file__))


def view_keff(d, s, i, t, known_until=None):
    """effective capacity the planner uses: actual up to period known_until, then assumed to persist"""
    if known_until is None or t <= known_until:
        return keff(d, s, i, t)
    return keff(d, s, i, known_until) if (i, known_until, s) in d["remaining"] else d["cap"][i]


def check(d, s, rules, smax=None, vmax=None, budget_factor=1.0, demand_factor=1.0, emin=None,
          force_backup=False, time_limit=300, known_until=None, fixed=None):
    N, T, P, B = LOTS, d["periods"], d["primary"], d["backup"]
    I = P + B
    EM = d["emin"] if emin is None else emin
    elig = {i: ("eligibility" not in rules) or (d["env"][i] >= EM and d["soc"][i] >= EM) for i in I}
    K = {(i, t): view_keff(d, s, i, t, known_until) if elig[i] else 0 for i in I for t in T}
    D = {t: round(d["demand"][t] * demand_factor) for t in T}
    M = {t: round(d["budget"][t] * budget_factor) for t in T}
    Cav = {t: sum(K[p, t] for p in P) for t in T}
    short = {t: Cav[t] < D[t] for t in T}
    idx, lb, ub, it = {}, [], [], []
    def var(key, lo, hi, integer):
        idx[key] = len(lb); lb.append(lo); ub.append(hi); it.append(integer)
    for t in T:
        for i in I:
            on = K[i, t] > 0 and not (i in B and "trigger" in rules and not short[t])
            if fixed and (i, t) in fixed:
                var(("L", i, t), fixed[i, t], fixed[i, t], 1)
            else:
                var(("L", i, t), 0, N if on else 0, 1)
            var(("x", i, t), 0, 1 if (on or (fixed and fixed.get((i, t), 0) > 0)) else 0, 1)
        var(("w", t), 0, 1 if (short[t] or "trigger" not in rules) else 0, 1)
        if t > T[0]:
            for p in P: var(("z", p, t), 0, 1, 1)
            for i in I: var(("u", i, t), 0, np.inf, 0)
    R, C, V, lo, hi = [], [], [], [], []
    def con(coefs, l, h):
        r = len(lo)
        for j, v in coefs.items():
            R.append(r); C.append(j); V.append(v)
        lo.append(l); hi.append(h)
    for t in T:
        supply = {idx[("L", i, t)]: K[i, t] for i in I}                        # N * quantity
        con(supply, N * D[t], (N * D[t] + N * D[t] * DELTA // 100) if "oversupply" in rules else np.inf)
        for i in I:
            L, x = idx[("L", i, t)], idx[("x", i, t)]
            con({L: 1, x: -1}, 0, np.inf); con({L: 1, x: -N}, -np.inf, 0)    # x = 1  <=>  L >= 1
        if "trigger" in rules:
            w = idx[("w", t)]
            for b in B: con({idx[("x", b, t)]: 1, w: -1}, -np.inf, 0)          # backup used -> w = 1
            for p in P:
                if K[p, t] > 0: con({idx[("L", p, t)]: 1, w: -N}, 0, np.inf)   # w = 1 -> primaries in full
        if "budget" in rules:
            con({idx[("L", i, t)]: d["cost"][(i, t)] * K[i, t] for i in I}, -np.inf, N * M[t])
        if t > T[0]:
            for p in P:
                z, x1, x0 = idx[("z", p, t)], idx[("x", p, t)], idx[("x", p, t - 1)]
                con({z: 1, x1: -1, x0: 1}, 0, np.inf); con({z: 1, x1: 1, x0: -1}, 0, np.inf)
                con({z: 1, x1: -1, x0: -1}, -np.inf, 0); con({z: 1, x1: 1, x0: 1}, -np.inf, 2)
            for i in I:
                u, a1, a0 = idx[("u", i, t)], idx[("L", i, t)], idx[("L", i, t - 1)]
                con({u: 1, a1: -K[i, t], a0: K[i, t - 1]}, 0, np.inf)
                con({u: 1, a1: K[i, t], a0: -K[i, t - 1]}, 0, np.inf)
    if "switch" in rules and smax is not None:
        con({idx[("z", p, t)]: 1 for p in P for t in T[1:]}, -np.inf, smax)
    if "variation" in rules and vmax is not None:
        con({idx[("u", i, t)]: 1 for i in I for t in T[1:]}, -np.inf, N * vmax)
    if force_backup:
        ok = [t for t in T if not short[t]]
        if not ok: return dict(feasible=None)
        con({idx[("x", b, t)]: 1 for b in B for t in ok}, 1, np.inf)
    A = coo_matrix((V, (R, C)), shape=(len(lo), len(lb))).tocsr()
    t0 = time.perf_counter()
    res = milp(np.zeros(len(lb)), constraints=LinearConstraint(A, lo, hi), integrality=np.array(it),
               bounds=Bounds(lb, ub), options={"time_limit": time_limit})
    out = dict(feasible={0: True, 2: False}.get(res.status), status=int(res.status),
               seconds=round(time.perf_counter() - t0, 3), variables=len(lb), constraints=len(lo))
    if res.status == 0:
        X = res.x
        lev = {(i, t): int(round(X[idx[("L", i, t)]])) for i in I for t in T}
        out["levels"] = lev
        per = []
        for t in T:
            q = {i: K[i, t] * lev[i, t] / N for i in I}
            supplied = sum(q.values()); cost = sum(d["cost"][(i, t)] * q[i] for i in I)
            per.append(dict(t=t, demand=D[t], primary_capacity=Cav[t], shortage=short[t], supplied=round(supplied),
                            DFR=round(100 * min(supplied, D[t]) / D[t], 1),
                            primaries=sum(1 for p in P if lev[p, t] > 0), backups=sum(1 for b in B if lev[b, t] > 0),
                            backup_qty=round(sum(q[b] for b in B)), cost=round(cost), budget=M[t],
                            budget_use=round(100 * cost / M[t], 1), BC=int(cost <= M[t] + 1e-6),
                            cap_ok=all(q[i] <= K[i, t] + 1e-9 for i in I)))
        out["per_period"] = per
        out["SS"] = sum(1 for p in P for t in T[1:] if (lev[p, t] > 0) != (lev[p, t - 1] > 0))
        out["OAV"] = round(sum(abs(K[i, t] * lev[i, t] - K[i, t - 1] * lev[i, t - 1]) / N for i in I for t in T[1:]))
    return out


def rolling(d, s, rules, smax=None, vmax=None, budget_factor=1.0):
    """re-plan every period as disruptions are revealed (Sec. 3.2.8): past decisions stay fixed,
    the current period's disruption is known and assumed to persist; returns the realised plan."""
    fixed, steps = {}, []
    for tau in d["periods"]:
        r = check(d, s, rules, smax, vmax, budget_factor, known_until=tau, fixed=fixed)
        steps.append(dict(period=tau, feasible=r["feasible"]))
        if not r["feasible"]:
            return dict(feasible=False, failed_at=tau, steps=steps)
        for i in d["primary"] + d["backup"]:
            fixed[i, tau] = r["levels"][i, tau]
    final = check(d, s, rules, smax, vmax, budget_factor, fixed=fixed)   # realised plan, actual capacities
    final.pop("levels", None)
    final["steps"] = steps
    return final


def smallest(feasible, lo, hi, integer=False, iters=14):
    if feasible(hi) is not True: return None
    if feasible(lo) is True: return lo
    for _ in range(iters):
        if integer and hi - lo <= 1: break
        mid = (lo + hi) // 2 if integer else (lo + hi) / 2
        if feasible(mid) is True: hi = mid
        else: lo = mid
    return hi


def largest(feasible, lo, hi, iters=14):
    if feasible(lo) is not True: return None
    if feasible(hi) is True: return hi
    for _ in range(iters):
        mid = (lo + hi) / 2
        if feasible(mid) is True: lo = mid
        else: hi = mid
    return lo


def experiments(n, log=print):
    d = read_instance(os.path.join(HERE, f"instance_{n}.lp"))
    pol = policy(d)
    no_stab = [r for r in RULES if r not in ("switch", "variation")]
    res = dict(scale=n, backups=len(d["backup"]), policy=pol, cases=[], verification=[])
    for s in SCENARIOS:
        case = dict(scenario=s, name=SCENARIO_NAMES[s])
        a = check(d, s, no_stab)
        b = check(d, s, RULES, pol["smax"], pol["vmax"])
        a.pop("levels", None); b.pop("levels", None)
        case["no_stability"] = a; case["with_policy"] = b
        for key, r, rules in (("no_stability", a, no_stab), ("with_policy", b, RULES)):
            if r["feasible"] is False:
                single = [x for x in rules if check(d, s, [y for y in rules if y != x], pol["smax"], pol["vmax"])["feasible"]]
                pairs = [] if single else [f"{x}+{y}" for k, x in enumerate(rules) for y in rules[k + 1:]
                                           if check(d, s, [z for z in rules if z not in (x, y)], pol["smax"], pol["vmax"])["feasible"]]
                case[key + "_binding"] = single or pairs
        rl = rolling(d, s, no_stab)
        case["rolling_no_stability"] = rl
        case["rolling_with_policy"] = rolling(d, s, RULES, pol["smax"], pol["vmax"])
        case["rolling_min_Smax"] = smallest(lambda v: rolling(d, s, no_stab + ["switch"], smax=v)["feasible"], 0, d["n"] * 3, integer=True) if rl["feasible"] else None
        case["min_Smax"] = smallest(lambda v: check(d, s, no_stab + ["switch"], smax=v)["feasible"], 0, d["n"] * 3, integer=True)
        case["min_Vmax"] = smallest(lambda v: check(d, s, no_stab + ["variation"], vmax=v)["feasible"], 0, 2 * sum(d["demand"].values()), integer=True, iters=24)
        case["min_budget_factor"] = smallest(lambda v: check(d, s, no_stab, budget_factor=v)["feasible"], 0.5, 3.0, iters=12)
        case["max_demand_factor"] = largest(lambda v: check(d, s, [r for r in no_stab if r != "budget"], demand_factor=v)["feasible"], 0.5, 2.0, iters=12)
        res["cases"].append(case)
        bp = b.get("per_period") or a.get("per_period") or []
        log(f"  {n:>5} {SCENARIO_NAMES[s]:<16} no-stab F={int(bool(a['feasible']))} policy F={int(bool(b['feasible']))} "
            f"binding: no-stab {case.get('no_stability_binding', '-')} policy {case.get('with_policy_binding', '-')} | backups/period "
            f"{[p['backups'] for p in bp]} | budget use {[p['budget_use'] for p in bp]} | "
            f"rolling F={int(bool(case['rolling_with_policy']['feasible']))} (fail t{case['rolling_with_policy'].get('failed_at', '-')}) rolling minS={case['rolling_min_Smax']} | minS={case['min_Smax']} minV={case['min_Vmax']} minB={None if case['min_budget_factor'] is None else round(case['min_budget_factor'], 3)} "
            f"maxD={None if case['max_demand_factor'] is None else round(case['max_demand_factor'], 3)} | {b['seconds']}s")
    for s in SCENARIOS:
        v = check(d, s, no_stab, force_backup=True)
        if "levels" in v: v.pop("levels")
        res["verification"].append(dict(scenario=s, backup_without_shortage_feasible=v["feasible"]))
    # sensitivity (as in Patil & Fatahi Valilai, Table B.13): ESG minimum and budget factor
    res["sensitivity_esg"] = {s: {em: check(d, s, no_stab, emin=em)["feasible"] for em in (30, 40, 45, 50, 55, 60)} for s in ("s0", "s2")}
    res["sensitivity_budget"] = {s: {bf: check(d, s, no_stab, budget_factor=bf)["feasible"] for bf in (0.95, 1.0, 1.05, 1.10, 1.15, 1.20, 1.30)} for s in SCENARIOS}
    return res


if __name__ == "__main__":
    scales = [int(x) for x in sys.argv[1:]] or [100, 500, 1000]
    out = []
    for n in scales:
        out.append(experiments(n))
    json.dump(out, open(os.path.join(HERE, "results_milp.json" if len(scales) == 3 else f"results_milp_{'_'.join(map(str, scales))}.json"), "w"), indent=1, default=str)
