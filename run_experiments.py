"""
run_experiments.py - run every experiment with clingo (ASP) and compare with the verification model
=====================================================================================================
Run from this folder:

    pip3 install clingo openpyxl scipy
    python3 run_experiments.py --scales 100        # quick, about a minute
    python3 run_experiments.py                     # all three scales
    python3 run_experiments.py --quick             # skip threshold searches and sensitivity

Experiments per scale (100 / 500 / 1000 primary suppliers) and scenario (S0-S4):
  A. Feasibility F_s, planning all four quarters with the scenario known (no stability limits,
     and with the stability policy S_max = 10% of primaries per period change, V_max = 40% of demand)
  B. Infeasibility diagnosis: requirements switched off one at a time, then in pairs
  C. Rolling re-planning (Sec. 3.2.8): each quarter is decided when its disruption becomes known,
     past decisions stay fixed, and the current disruption is assumed to persist
  D. Thresholds by repeated feasibility checks: smallest S_max, V_max and budget factor,
     largest demand factor (the "failure points")
  E. Verification: a backup forced into a period without shortage must be UNSATISFIABLE
  F. Sensitivity: per-supplier ESG minimum and budget factor
Writes results_asp.json and results_asp.csv. If results_milp.json is present (python3 milp_check.py),
each feasibility answer is compared with the verification model and marked MATCH or CHECK.
"""
import argparse, csv, json, os, re, sys, time

try:
    import clingo
except ImportError:
    sys.exit("clingo is not installed. Run:  pip3 install clingo")
from common import (read_instance, keff, policy, run_facts, with_esg_minimum, SCENARIOS, SCENARIO_NAMES, RULES, LOTS)

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = open(os.path.join(HERE, "model.lp")).read()
TIME_LIMIT = 120


def solve(text, facts):
    """one feasibility check; returns (True/False/None, chosen levels {(i,t): L}, ground s, solve s)"""
    ctl = clingo.Control(["--models=1"], logger=lambda c, m: None)
    ctl.add("base", [], text + "\n" + MODEL + "\n" + facts)
    t0 = time.perf_counter(); ctl.ground([("base", [])]); tg = time.perf_counter() - t0
    levels = {}
    def on_model(m):
        for a in m.symbols(shown=True):
            if a.name == "q":
                levels[(str(a.arguments[0]), a.arguments[1].number)] = a.arguments[2].number
    with ctl.solve(on_model=on_model, async_=True) as h:
        if not h.wait(TIME_LIMIT):
            h.cancel(); return None, {}, round(tg, 3), round(time.perf_counter() - t0 - tg, 3)
        r = h.get()
    ts = time.perf_counter() - t0 - tg
    return (True if r.satisfiable else False if r.unsatisfiable else None), levels, round(tg, 3), round(ts, 3)


def check(d, s, rules, smax=None, vmax=None, budget_factor=1.0, demand_factor=1.0, text=None, extra=""):
    f = run_facts(d, s, rules, smax, vmax, budget_factor, demand_factor) + "\n" + extra
    return solve(text or d["text"], f)


def metrics(d, s, levels, budget_factor=1.0):
    N, T = LOTS, d["periods"]
    per = []
    for t in T:
        q = {i: keff(d, s, i, t) * levels.get((i, t), 0) / N for i in d["primary"] + d["backup"]}
        sup = sum(q.values()); cost = sum(d["cost"][(i, t)] * v for i, v in q.items())
        M = round(d["budget"][t] * budget_factor); D = d["demand"][t]
        per.append(dict(t=t, demand=D, supplied=round(sup), DFR=round(100 * min(sup, D) / D, 1),
                        primaries=sum(1 for p in d["primary"] if levels.get((p, t), 0) > 0),
                        backups=sum(1 for b in d["backup"] if levels.get((b, t), 0) > 0),
                        backup_qty=round(sum(q[b] for b in d["backup"])), cost=round(cost), budget=M,
                        budget_use=round(100 * cost / M, 1), BC=int(cost <= M)))
    sel = lambda i, t: levels.get((i, t), 0) > 0
    SS = sum(1 for p in d["primary"] for t in T[1:] if sel(p, t) != sel(p, t - 1))
    OAV = round(sum(abs(keff(d, s, i, t) * levels.get((i, t), 0) - keff(d, s, i, t - 1) * levels.get((i, t - 1), 0)) / N
                    for i in d["primary"] + d["backup"] for t in T[1:]))
    return per, SS, OAV


def rolling(d, s, rules, smax=None, vmax=None):
    """re-plan each quarter as its disruption becomes known; past decisions fixed"""
    fixed = {}
    for tau in d["periods"]:
        view = []                                    # planner's view: actual up to tau, then tau's state persists
        for (i, t, sc), p in d["remaining"].items():
            if sc == s and t <= tau:
                view.append(f"remaining({i},{t},view,{p}).")
                if t == tau:
                    view += [f"remaining({i},{u},view,{p})." for u in d["periods"] if u > tau]
        fx = " ".join(f"fix({i},{t},{L})." for (i, t), L in fixed.items())
        f = run_facts(d, "view", rules, smax, vmax) + "\n" + "\n".join(view) + "\n" + fx
        ok, lev, _, _ = solve(d["text"], f)
        if not ok:
            return dict(feasible=ok, failed_at=tau)
        for i in d["primary"] + d["backup"]:
            fixed[(i, tau)] = lev.get((i, tau), 0)
    per, SS, OAV = metrics(d, s, fixed)
    return dict(feasible=True, SS=SS, OAV=OAV, per_period=per)


def smallest(fn, lo, hi, integer=False, iters=14):
    if fn(hi) is not True: return None
    if fn(lo) is True: return lo
    for _ in range(iters):
        if integer and hi - lo <= 1: break
        mid = (lo + hi) // 2 if integer else (lo + hi) / 2
        if fn(mid) is True: hi = mid
        else: lo = mid
    return hi


def largest(fn, lo, hi, iters=14):
    if fn(lo) is not True: return None
    if fn(hi) is True: return hi
    for _ in range(iters):
        mid = (lo + hi) / 2
        if fn(mid) is True: lo = mid
        else: hi = mid
    return lo


def main():
    global TIME_LIMIT
    ap = argparse.ArgumentParser()
    ap.add_argument("--scales", type=int, nargs="+", default=[100, 500, 1000])
    ap.add_argument("--quick", action="store_true", help="skip thresholds and sensitivity")
    ap.add_argument("--time-limit", type=float, default=120)
    a = ap.parse_args(); TIME_LIMIT = a.time_limit
    ref = {}
    if os.path.exists(os.path.join(HERE, "results_milp.json")):
        for r in json.load(open(os.path.join(HERE, "results_milp.json"))):
            for c in r["cases"]:
                ref[(r["scale"], c["scenario"])] = c
    cmp = lambda got, exp: "" if exp is None else ("MATCH" if got == exp else "CHECK")
    print(f"clingo {clingo.__version__} | order levels {LOTS} | reference model {'loaded' if ref else 'not found'}")
    out, rows = [], []
    for n in a.scales:
        d = read_instance(os.path.join(HERE, f"instance_{n}.lp"))
        pol = policy(d); no_stab = [r for r in RULES if r not in ("switch", "variation")]
        print(f"\n=== {n} primary / {len(d['backup'])} backup suppliers | policy S_max={pol['smax']} V_max={pol['vmax']} t ===")
        print(f"  {'scenario':<16} {'F(no stab)':<11} {'F(policy)':<10} {'check':<6} {'ground+solve s':>14}  backups per quarter | budget use %")
        res = dict(scale=n, policy=pol, cases=[])
        for s in SCENARIOS:
            c = dict(scenario=s, name=SCENARIO_NAMES[s])
            fa, la, ga, sa = check(d, s, no_stab)
            fb, lb, gb, sb = check(d, s, RULES, pol["smax"], pol["vmax"])
            r0 = ref.get((n, s), {})
            exp_a = r0.get("no_stability", {}).get("feasible"); exp_b = r0.get("with_policy", {}).get("feasible")
            c.update(F_no_stability=fa, F_policy=fb, ground_s=gb, solve_s=sb,
                     match=cmp((fa, fb), (exp_a, exp_b) if r0 else None))
            lev = lb if fb else la
            if lev:
                c["per_period"], c["SS"], c["OAV"] = metrics(d, s, lev)
            for key, f, rules in (("no_stability", fa, no_stab), ("policy", fb, RULES)):
                if f is False:
                    single = [x for x in rules if check(d, s, [y for y in rules if y != x], pol["smax"], pol["vmax"])[0]]
                    pairs = [] if single else [f"{x}+{y}" for k, x in enumerate(rules) for y in rules[k + 1:]
                                               if check(d, s, [z for z in rules if z not in (x, y)], pol["smax"], pol["vmax"])[0]]
                    c[key + "_binding"] = single or pairs
            detail = (" ".join(f"Q{p['t']}:{p['backups']}" for p in c.get("per_period", [])) + " | " +
                      " ".join(str(p["budget_use"]) for p in c.get("per_period", []))) if lev else \
                     "binding: " + ", ".join(c.get("no_stability_binding", []) or c.get("policy_binding", []))
            print(f"  {SCENARIO_NAMES[s]:<16} {str(fa):<11} {str(fb):<10} {c['match']:<6} {gb + sb:>14.2f}  {detail}")
            c["rolling_policy"] = rolling(d, s, RULES, pol["smax"], pol["vmax"])
            c["rolling_no_stability"] = rolling(d, s, no_stab)
            rp, rn = c["rolling_policy"], c["rolling_no_stability"]
            print(f"  {'':<16} rolling re-planning: policy {'feasible' if rp['feasible'] else 'fails in Q' + str(rp.get('failed_at'))}"
                  f" | without limits {'feasible, switches=' + str(rn.get('SS')) if rn['feasible'] else 'fails in Q' + str(rn.get('failed_at'))}")
            if not a.quick:
                c["min_Smax"] = smallest(lambda v: check(d, s, no_stab + ["switch"], smax=v)[0], 0, n * 3, integer=True)
                c["min_Vmax"] = smallest(lambda v: check(d, s, no_stab + ["variation"], vmax=v)[0], 0, 2 * sum(d["demand"].values()), integer=True, iters=24)
                c["min_budget_factor"] = smallest(lambda v: check(d, s, no_stab, budget_factor=v)[0], 0.5, 3.0, iters=12)
                c["max_demand_factor"] = largest(lambda v: check(d, s, [r for r in no_stab if r != "budget"], demand_factor=v)[0], 0.5, 2.0, iters=12)
                th = {k: c[k] for k in ("min_Smax", "min_Vmax", "min_budget_factor", "max_demand_factor")}
                exp = {k: r0.get(k) for k in th} if r0 else None
                close = exp and all((th[k] is None and exp[k] is None) or (th[k] is not None and exp[k] is not None and
                                    abs(th[k] - exp[k]) <= max(1, 0.01 * abs(exp[k]))) for k in th)
                c["threshold_match"] = "" if not exp else ("MATCH" if close else "CHECK")
                print(f"  {'':<16} thresholds: S_max>={th['min_Smax']} V_max>={th['min_Vmax']} "
                      f"budget factor>={None if th['min_budget_factor'] is None else round(th['min_budget_factor'], 3)} "
                      f"demand factor<={None if th['max_demand_factor'] is None else round(th['max_demand_factor'], 3)} {c['threshold_match']}")
            res["cases"].append(c)
            rows.append(dict(scale=n, scenario=SCENARIO_NAMES[s], F_no_stability=fa, F_policy=fb, match=c["match"],
                             binding=";".join(c.get("policy_binding", []) or c.get("no_stability_binding", [])),
                             SS=c.get("SS"), OAV=c.get("OAV"),
                             backups_per_quarter="/".join(str(p["backups"]) for p in c.get("per_period", [])),
                             budget_use_pct="/".join(str(p["budget_use"]) for p in c.get("per_period", [])),
                             rolling_policy=("feasible" if rp["feasible"] else f"fails Q{rp.get('failed_at')}"),
                             min_Smax=c.get("min_Smax"), min_Vmax=c.get("min_Vmax"),
                             min_budget_factor=c.get("min_budget_factor"), max_demand_factor=c.get("max_demand_factor"),
                             ground_s=gb, solve_s=sb))
        v = [check(d, s, no_stab, extra="enable(force_backup_without_shortage).")[0] for s in SCENARIOS]
        res["verification_backup_without_shortage"] = v
        print(f"  verification: backup forced into a quarter without shortage -> "
              f"{'UNSATISFIABLE in every scenario (correct)' if all(x is False for x in v) else 'CHECK ' + str(v)}")
        if not a.quick:
            res["sensitivity_esg"] = {s: {em: check(d, s, no_stab, text=with_esg_minimum(d, em))[0] for em in (30, 40, 45, 50, 55, 60)} for s in ("s0", "s2")}
            res["sensitivity_budget"] = {s: {bf: check(d, s, no_stab, budget_factor=bf)[0] for bf in (0.95, 1.0, 1.05, 1.10, 1.15, 1.20, 1.30)} for s in SCENARIOS}
            print(f"  sensitivity ESG minimum (S0): {res['sensitivity_esg']['s0']}")
        out.append(res)
    json.dump(out, open(os.path.join(HERE, "results_asp.json"), "w"), indent=1, default=str)
    with open(os.path.join(HERE, "results_asp.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    n_check = sum(1 for r in rows if r["match"] == "CHECK")
    print(f"\nDone. Saved results_asp.json and results_asp.csv. Feasibility answers that differ from the reference: {n_check}")


if __name__ == "__main__":
    main()
