"""
generate_data.py - reproducible synthetic dataset for multi-period fertilizer procurement
=========================================================================================
Builds three scales in the style of Patil & Fatahi Valilai (2026): 100, 500 and 1000 primary
suppliers with one backup supplier per three primaries (33 / 166 / 333), and writes for each scale
    dataset_<n>.xlsx   readable tables (suppliers, prices per period, demand and budget, scenarios)
    instance_<n>.lp    the same data as ASP facts for model.lp

Design (all values synthetic, seeded, fertilizer-crisis inspired):
  * 4 quarterly procurement periods; demand is seasonal (spring peak in Q3 of the planning year)
    and set as a share of eligible primary capacity: Q1 50%, Q2 70%, Q3 80%, Q4 55%.
  * Primary suppliers belong to four supply regions:
        R1 major exporting region   25%  high capacity, lowest price, lower ESG scores
        R2 phosphate region         20%
        R3 nitrogen region          25%
        R4 domestic / regional      30%  smaller, more expensive, higher ESG scores
  * Unit prices follow a crisis price index per quarter: 1.00, 1.30, 1.55, 1.20.
  * Backup suppliers: capacity 100-300 t, price premium 30-80 % over the mean primary price.
  * Disruption scenarios (Section 4.1, Table 4), as remaining-capacity percentages per period:
        S0 normal       none
        S1 partial      20 % of primaries keep 50 % of capacity in Q2-Q3 (energy-price curtailment)
        S2 region loss  all R1 suppliers unavailable in Q2-Q4 (export restriction / sanction)
        S3 multi-outage 30 % of primaries unavailable in Q3 (peak season logistics disruption)
        S4 compound     S1 + S2 + S3 together (successive, overlapping shocks)
  * Budget per period: M_t = budget_factor x D_t x mean primary unit price in period t (factor 1.15).
  * Per-supplier sustainability minimum: env and soc score >= 40 (0-100 scale).
"""
import os, random

SEED = 2026
SCALES = [100, 500, 1000]
PERIODS = [1, 2, 3, 4]
PERIOD_NAMES = {1: "Q1", 2: "Q2", 3: "Q3", 4: "Q4"}
DEMAND_SHARE = {1: 0.50, 2: 0.70, 3: 0.80, 4: 0.55}
PRICE_INDEX = {1: 1.00, 2: 1.30, 3: 1.55, 4: 1.20}
REGIONS = [("R1", 0.25, (150, 300), (290, 340), (35, 85)),     # name, share, capacity, base price, ESG range
           ("R2", 0.20, (60, 200), (320, 380), (40, 95)),
           ("R3", 0.25, (60, 200), (310, 370), (40, 95)),
           ("R4", 0.30, (40, 160), (360, 440), (60, 100))]
BUDGET_FACTOR = 1.15
EMIN = GMIN = 40
SCENARIOS = ["S0", "S1", "S2", "S3", "S4"]
SCENARIO_TEXT = {
    "S0": "Normal: no disruption",
    "S1": "Partial: 20% of primaries keep 50% of capacity in Q2-Q3",
    "S2": "Region loss: all R1 (major exporting region) suppliers unavailable in Q2-Q4",
    "S3": "Multi-supplier outage: 30% of primaries unavailable in Q3 (peak)",
    "S4": "Compound: S1 + S2 + S3 together",
}


def build(n, seed=SEED):
    rng = random.Random(seed + n)
    P, B = [], []
    width = 3 if n < 1000 else 4
    counts = [round(share * n) for _, share, *_ in REGIONS]
    counts[-1] = n - sum(counts[:-1])
    k = 0
    for (reg, _, cap, price, esg), cnt in zip(REGIONS, counts):
        for _ in range(cnt):
            k += 1
            P.append(dict(id=None, region=reg, cap=rng.randint(*cap),
                          base_price=rng.randint(*price), env=rng.randint(*esg), soc=rng.randint(*esg)))
    rng.shuffle(P)                                     # ids are not ordered by region
    for i, s in enumerate(P, 1):
        s["id"] = f"p{i:0{width}d}"
    mean_base = sum(s["base_price"] for s in P) / n
    nb = n // 3
    for j in range(1, nb + 1):
        B.append(dict(id=f"b{j:0{width}d}", region="backup", cap=rng.randint(100, 300),
                      base_price=round(mean_base * rng.uniform(1.30, 1.80)),
                      env=rng.randint(50, 100), soc=rng.randint(50, 100)))
    eligible = lambda s: s["env"] >= EMIN and s["soc"] >= GMIN
    C = sum(s["cap"] for s in P if eligible(s))
    demand = {t: round(DEMAND_SHARE[t] * C) for t in PERIODS}
    price = {s["id"]: {t: round(s["base_price"] * PRICE_INDEX[t]) for t in PERIODS} for s in P + B}
    mean_price = {t: sum(price[s["id"]][t] for s in P) / n for t in PERIODS}
    budget = {t: round(BUDGET_FACTOR * demand[t] * mean_price[t]) for t in PERIODS}

    # disruption sets (seeded, independent of supplier order)
    ids = sorted(s["id"] for s in P)
    srng = random.Random(seed * 7 + n)
    partial = set(srng.sample(ids, round(0.20 * n)))
    outage = set(srng.sample(ids, round(0.30 * n)))
    region1 = {s["id"] for s in P if s["region"] == "R1"}
    rem = {sc: {} for sc in SCENARIOS}                  # rem[sc][(supplier, t)] = remaining capacity %
    def put(sc, sset, periods, pct):
        for s in sset:
            for t in periods:
                rem[sc][(s, t)] = min(pct, rem[sc].get((s, t), 100))
    put("S1", partial, [2, 3], 50)
    put("S2", region1, [2, 3, 4], 0)
    put("S3", outage, [3], 0)
    for sc, sset, periods, pct in [("S4", partial, [2, 3], 50), ("S4", region1, [2, 3, 4], 0), ("S4", outage, [3], 0)]:
        put(sc, sset, periods, pct)
    return dict(n=n, P=sorted(P, key=lambda s: s["id"]), B=B, demand=demand, price=price, budget=budget,
                mean_price=mean_price, rem=rem, C=C, partial=sorted(partial), outage=sorted(outage),
                region1=sorted(region1))


def write_lp(d, path):
    L = [f"%% Fertilizer procurement instance: {d['n']} primary / {len(d['B'])} backup suppliers, 4 periods, 5 scenarios",
         f"%% Generated by generate_data.py (seed {SEED}+{d['n']}). Units: tonnes, EUR.", ""]
    L.append(" ".join(f"period({t})." for t in PERIODS))
    L.append(" ".join(f"scenario({sc.lower()})." for sc in SCENARIOS))
    L.append(f"emin({EMIN}). gmin({GMIN}).")
    for t in PERIODS:
        L.append(f"demand({t},{d['demand'][t]}). budget({t},{d['budget'][t]}).")
    L.append("")
    for s in d["P"]:
        L.append(f"primary({s['id']}). cap({s['id']},{s['cap']}). env({s['id']},{s['env']}). soc({s['id']},{s['soc']}). region({s['id']},{s['region'].lower()}).")
    for b in d["B"]:
        L.append(f"backup({b['id']}). cap({b['id']},{b['cap']}). env({b['id']},{b['env']}). soc({b['id']},{b['soc']}).")
    L.append("")
    for s in d["P"] + d["B"]:
        L.append(" ".join(f"cost({s['id']},{t},{d['price'][s['id']][t]})." for t in PERIODS))
    L.append("")
    L.append("% remaining capacity in percent under each scenario (absent = 100)")
    for sc in SCENARIOS:
        for (s, t), pct in sorted(d["rem"][sc].items()):
            L.append(f"remaining({s},{t},{sc.lower()},{pct}).")
    open(path, "w").write("\n".join(L) + "\n")


def write_xlsx(d, path):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    head = Font(bold=True, color="FFFFFF"); fill = PatternFill("solid", fgColor="1F4E78")
    def sheet(title, caption, header, rows, first=False):
        ws = wb.active if first else wb.create_sheet()
        ws.title = title
        ws["A1"] = caption; ws["A1"].font = Font(bold=True, size=12, color="1F4E78")
        for j, h in enumerate(header, 1):
            c = ws.cell(row=3, column=j, value=h); c.font = head; c.fill = fill
            c.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[c.column_letter].width = max(12, len(h) + 2)
        for i, r in enumerate(rows, 4):
            for j, v in enumerate(r, 1):
                ws.cell(row=i, column=j, value=v)
        ws.freeze_panes = "A4"
    sheet("Primary Suppliers", f"Primary Suppliers - {d['n']} suppliers",
          ["Supplier ID", "Region", "Capacity k (t/period)", "Base price (EUR/t)", "Env score e", "Soc score g", "Eligible (>=40)"],
          [[s["id"], s["region"], s["cap"], s["base_price"], s["env"], s["soc"], "Yes" if s["env"] >= EMIN and s["soc"] >= GMIN else "No"] for s in d["P"]], first=True)
    sheet("Backup Suppliers", f"Backup Suppliers - {len(d['B'])} suppliers",
          ["Supplier ID", "Capacity k (t/period)", "Base price (EUR/t)", "Env score e", "Soc score g"],
          [[b["id"], b["cap"], b["base_price"], b["env"], b["soc"]] for b in d["B"]])
    sheet("Prices by Period", "Unit price c_it (EUR/t) = base price x crisis index (1.00, 1.30, 1.55, 1.20)",
          ["Supplier ID"] + [PERIOD_NAMES[t] for t in PERIODS],
          [[s["id"]] + [d["price"][s["id"]][t] for t in PERIODS] for s in d["P"] + d["B"]])
    sheet("Demand and Budget", f"Demand D_t (t) and budget M_t (EUR) per period; eligible primary capacity = {d['C']} t",
          ["Period", "Demand share of capacity", "Demand D_t (t)", "Price index", "Mean primary price (EUR/t)", "Budget M_t (EUR)"],
          [[PERIOD_NAMES[t], DEMAND_SHARE[t], d["demand"][t], PRICE_INDEX[t], round(d["mean_price"][t], 1), d["budget"][t]] for t in PERIODS])
    rows = []
    for sc in SCENARIOS:
        if not d["rem"][sc]:
            rows.append([sc, SCENARIO_TEXT[sc], "-", "-", "-"])
        for (s, t), pct in sorted(d["rem"][sc].items()):
            rows.append([sc, SCENARIO_TEXT[sc], s, PERIOD_NAMES[t], pct])
    sheet("Disruption Scenarios", "Remaining capacity r_its in percent (0 = unavailable, a_its = 0); suppliers not listed keep 100%",
          ["Scenario", "Description", "Supplier ID", "Period", "Remaining capacity %"], rows)
    sheet("Policy Parameters", "Policy parameters used in the experiments",
          ["Parameter", "Symbol", "Value"],
          [["Minimum environmental score", "E_min", EMIN], ["Minimum social score", "G_min", GMIN],
           ["Budget factor (M_t = factor x D_t x mean price)", "-", BUDGET_FACTOR],
           ["Max supplier switches (policy)", "S_max", f"10% of primaries per period change = {int(0.10 * d['n'] * 3)}"],
           ["Max order-allocation variation (policy)", "V_max", f"40% of total demand = {int(0.40 * sum(d['demand'].values()))} t"],
           ["Over-supply allowance", "delta", "5% of demand"],
           ["Order levels", "N", "2 (half or full effective capacity)"],
           ["Random seed", "-", f"{SEED}+{d['n']}"]])
    wb.save(path)


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    for n in SCALES:
        d = build(n)
        write_lp(d, os.path.join(here, f"instance_{n}.lp"))
        write_xlsx(d, os.path.join(here, f"dataset_{n}.xlsx"))
        print(f"{n:>5} primary, {len(d['B']):>4} backup | eligible primary capacity {d['C']} t | demand "
              f"{[d['demand'][t] for t in PERIODS]} | backup capacity {sum(b['cap'] for b in d['B'])} t")
