"""make_report.py - turn results_milp*.json (or results_asp.json) into results_summary.md and results_summary.csv"""
import csv, glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else None
data = []
if src:
    data = json.load(open(os.path.join(HERE, src)))
else:
    for f in sorted(glob.glob(os.path.join(HERE, "results_milp_*.json"))):
        data += json.load(open(f))
    data.sort(key=lambda r: r["scale"])
yn = lambda v: "1" if v is True else "0" if v is False else "?"
r3 = lambda v: "-" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))
L = ["# Results: feasibility-based multi-period fertilizer procurement", "",
     "Policy: S_max = 10% of primaries per quarter change, V_max = 40% of total demand; budget M_t = 1.15 x D_t x mean primary price; "
     "per-supplier ESG minimum 40; order levels half / full effective capacity; over-supply <= 5%.", ""]
L += ["## Table A. Feasibility per scenario (all four quarters planned with the scenario known)", "",
      "| Scale | Scenario | F_s (no stability limits) | F_s (stability policy) | Binding requirement | Backups per quarter | Budget use per quarter (%) | SS | OAV (t) | Solve time (s) |",
      "|---|---|---|---|---|---|---|---|---|---|"]
rows = []
for r in data:
    for c in r["cases"]:
        a, b = c["no_stability"], c["with_policy"]
        sol = b if b.get("feasible") else a
        per = sol.get("per_period") or []
        bind = c.get("with_policy_binding") or c.get("no_stability_binding") or []
        L.append(f"| {r['scale']} | {c['name']} | {yn(a['feasible'])} | {yn(b['feasible'])} | {', '.join(bind) or '-'} | "
                 f"{'/'.join(str(p['backups']) for p in per) or '-'} | {'/'.join(str(p['budget_use']) for p in per) or '-'} | "
                 f"{sol.get('SS', '-')} | {sol.get('OAV', '-')} | {b['seconds']} |")
        rp = c.get("rolling_with_policy", {}); rn = c.get("rolling_no_stability", {})
        rows.append(dict(scale=r["scale"], scenario=c["name"], F_no_stability=yn(a["feasible"]), F_policy=yn(b["feasible"]),
                         binding=";".join(bind), backups_per_quarter="/".join(str(p["backups"]) for p in per),
                         backup_tonnes_per_quarter="/".join(str(p["backup_qty"]) for p in per),
                         budget_use_pct="/".join(str(p["budget_use"]) for p in per), DFR_pct="/".join(str(p["DFR"]) for p in per),
                         SS=sol.get("SS"), OAV=sol.get("OAV"),
                         rolling_policy="feasible" if rp.get("feasible") else f"fails Q{rp.get('failed_at')}",
                         rolling_switches_no_limit=rn.get("SS") if rn.get("feasible") else f"fails Q{rn.get('failed_at')}",
                         rolling_min_Smax=c.get("rolling_min_Smax"), min_Smax=c.get("min_Smax"), min_Vmax=c.get("min_Vmax"),
                         min_budget_factor=c.get("min_budget_factor"), max_demand_factor=c.get("max_demand_factor"),
                         seconds=b["seconds"], variables=b["variables"], constraints=b["constraints"]))
L += ["", "## Table B. Rolling re-planning (each quarter decided when its disruption becomes known; past decisions fixed)", "",
      "| Scale | Scenario | Stability policy | Policy S_max | Switches needed (approx.) |", "|---|---|---|---|---|"]
for r in data:
    for c in r["cases"]:
        rp = c.get("rolling_with_policy", {})
        L.append(f"| {r['scale']} | {c['name']} | {'feasible' if rp.get('feasible') else 'fails in Q' + str(rp.get('failed_at'))} | "
                 f"{r['policy']['smax']} | {r3(c.get('rolling_min_Smax'))} |")
L += ["", "## Table C. Thresholds found by repeated feasibility checks (no optimisation)", "",
      "| Scale | Scenario | Smallest S_max | Smallest V_max (t) | Smallest budget factor (x M_t) | Largest demand factor (x D_t) |",
      "|---|---|---|---|---|---|"]
for r in data:
    for c in r["cases"]:
        L.append(f"| {r['scale']} | {c['name']} | {r3(c.get('min_Smax'))} | {r3(c.get('min_Vmax'))} | {r3(c.get('min_budget_factor'))} | {r3(c.get('max_demand_factor'))} |")
L += ["", "## Table D. Sensitivity", ""]
for r in data:
    se = r.get("sensitivity_esg", {}); sb = r.get("sensitivity_budget", {})
    L.append(f"**{r['scale']} suppliers.** ESG minimum (feasible?): " +
             "; ".join(f"{k.upper()}: " + ", ".join(f"{em}->{yn(v)}" for em, v in vals.items()) for k, vals in se.items()) +
             ". Budget factor: " + "; ".join(f"{k.upper()}: " + ", ".join(f"{bf}->{yn(v)}" for bf, v in vals.items()) for k, vals in sb.items()) + ".")
    L.append("")
L += ["## Verification", ""]
for r in data:
    v = r.get("verification", [])
    L.append(f"- {r['scale']} suppliers: backup forced into a quarter without shortage is infeasible in "
             f"{sum(1 for x in v if x['backup_without_shortage_feasible'] is False)}/{len(v)} scenarios (expected all).")
open(os.path.join(HERE, "results_summary.md"), "w").write("\n".join(L) + "\n")
with open(os.path.join(HERE, "results_summary.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print("\n".join(L))
