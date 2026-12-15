"""Shared helpers: read an instance_<n>.lp file and the experiment settings used by both runners."""
import re

SCENARIOS = ["s0", "s1", "s2", "s3", "s4"]
SCENARIO_NAMES = {"s0": "S0 Normal", "s1": "S1 Partial", "s2": "S2 Region loss",
                  "s3": "S3 Multi-outage", "s4": "S4 Compound"}
RULES = ["eligibility", "oversupply", "trigger", "budget", "switch", "variation"]
LOTS = 2            # order levels: half or full effective capacity
DELTA = 5           # over-supply allowance, % of demand
SMAX_SHARE = 0.10   # policy: S_max = 10% of primaries per period change
VMAX_SHARE = 0.40   # policy: V_max = 40% of total demand


def read_instance(path):
    text = open(path).read()
    num = lambda pat: [tuple(int(x) if x.lstrip("-").isdigit() else x for x in m) for m in re.findall(pat, text)]
    d = dict(text=text,
             periods=sorted(int(t) for t in re.findall(r"period\((\d+)\)", text)),
             primary=sorted(set(re.findall(r"primary\((\w+)\)", text))),
             backup=sorted(set(re.findall(r"backup\((\w+)\)", text))),
             cap={i: int(k) for i, k in re.findall(r"\bcap\((\w+),(\d+)\)", text)},
             env={i: int(k) for i, k in re.findall(r"\benv\((\w+),(\d+)\)", text)},
             soc={i: int(k) for i, k in re.findall(r"\bsoc\((\w+),(\d+)\)", text)},
             demand={int(t): int(v) for t, v in re.findall(r"\bdemand\((\d+),(\d+)\)", text)},
             budget={int(t): int(v) for t, v in re.findall(r"\bbudget\((\d+),(\d+)\)", text)},
             emin=int(re.search(r"emin\((\d+)\)", text).group(1)),
             gmin=int(re.search(r"gmin\((\d+)\)", text).group(1)))
    d["cost"] = {}
    for i, t, c in re.findall(r"\bcost\((\w+),(\d+),(\d+)\)", text):
        d["cost"][(i, int(t))] = int(c)
    d["remaining"] = {}
    for i, t, s, p in re.findall(r"remaining\((\w+),(\d+),(\w+),(\d+)\)", text):
        d["remaining"][(i, int(t), s)] = int(p)
    d["n"] = len(d["primary"])
    return d


def keff(d, s, i, t):
    p = d["remaining"].get((i, t, s))
    return d["cap"][i] if p is None else d["cap"][i] * p // 100


def policy(d):
    return dict(smax=int(SMAX_SHARE * d["n"] * (len(d["periods"]) - 1)),
                vmax=int(VMAX_SHARE * sum(d["demand"].values())))


def run_facts(d, scenario, rules, smax=None, vmax=None, budget_factor=1.0, demand_factor=1.0):
    """facts that select the scenario and set the requirement levels for one feasibility check"""
    f = [f"active({scenario}).", f"lots({LOTS}).", f"delta({DELTA})."]
    for t in d["periods"]:
        f.append(f"dem({t},{round(d['demand'][t] * demand_factor)}). bud({t},{round(d['budget'][t] * budget_factor)}).")
    if smax is not None: f.append(f"smax({int(smax)}).")
    if vmax is not None: f.append(f"vmax({int(vmax)}).")
    f += [f"enable({r})." for r in rules]
    return "\n".join(f)


def with_esg_minimum(d, value):
    """instance text with E_min = G_min = value (for the sensitivity analysis)"""
    return re.sub(r"emin\(\d+\)\. gmin\(\d+\)\.", f"emin({value}). gmin({value}).", d["text"])
