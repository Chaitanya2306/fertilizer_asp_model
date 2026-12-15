# fertilizer_asp_model

Synthetic multi-period fertilizer procurement dataset and a feasibility-based Answer Set Programming (ASP) model
for supplier selection under supply chain disruptions, with budget, supplier-stability and ESG rules.

This repository contains the data, model and code for the research project
*"Optimising Fertilizer Procurement Costs and Supplier Stability Under Supply Chain Disruptions"*
(Constructor University, 2026). It extends the declarative supplier-selection approach and repository of
Patil & Fatahi Valilai (2026): a synthetic dataset at three scales, an ASP model, and scripts that run every experiment.

| File | What it is |
|---|---|
| `generate_data.py` | Builds the synthetic dataset (seeded, reproducible) |
| `dataset_100.xlsx`, `dataset_500.xlsx`, `dataset_1000.xlsx` | The data as readable tables |
| `instance_100.lp`, `instance_500.lp`, `instance_1000.lp` | The same data as ASP facts |
| `model.lp` | The ASP model (Section 3): feasibility only, no `#minimize` |
| `run_experiments.py` | Runs every experiment with clingo; compares with the verification model |
| `milp_check.py` | Verification model (Section 3.3.4): same rules, HiGHS with a zero objective |
| `common.py` | Shared settings and data reader |
| `make_report.py` | Turns result files into `results_summary.md` / `.csv` |
| `results_milp.json`, `results_summary.md`, `results_summary.csv` | Results of the verification model |
| `compare_omkar.py`, `comparison.json` | Runs the model of Patil & Fatahi Valilai (2026) on this dataset; comparison results |
| `fig_switches.png`, `fig_budget.png` | Figures 2 and 3 of the paper (1,000-supplier scale) |

## Run

    pip3 install clingo openpyxl scipy
    python3 run_experiments.py --scales 100      # ASP, quick (about a minute)
    python3 run_experiments.py                   # ASP, all three scales
    python3 milp_check.py                        # verification model (no clingo needed)
    python3 generate_data.py                     # rebuild the dataset (same seed -> same data)

To run the comparison, first download the repository of Patil & Fatahi Valilai
(https://github.com/omkarvpatil18/My_publication_codes) and point to its `EAAI-main` folder:

    OMKAR_DIR=~/Downloads/EAAI-main python3 compare_omkar.py

`run_experiments.py` prints MATCH / CHECK against `results_milp.json` and writes `results_asp.json` / `results_asp.csv`.

## Dataset (synthetic, fertilizer-crisis inspired)

- 100 / 500 / 1000 primary suppliers, one backup per three primaries (33 / 166 / 333), as in Patil & Fatahi Valilai.
- Four quarterly periods; seasonal demand = 50 / 70 / 80 / 55 % of eligible primary capacity.
- Primary suppliers in four supply regions: R1 major exporting region (25 %, high capacity, cheapest, lower ESG),
  R2 phosphate (20 %), R3 nitrogen (25 %), R4 domestic (30 %, smaller, dearer, higher ESG).
- Prices follow a crisis index per quarter: 1.00, 1.30, 1.55, 1.20. Backups cost 30-80 % more.
- Budget M_t = 1.15 x D_t x mean primary price in quarter t. Per-supplier ESG minimum: 40 (0-100).

| Scenario | Disruption | Analogue |
|---|---|---|
| S0 Normal | none | pre-crisis reference |
| S1 Partial | 20 % of primaries keep 50 % of capacity in Q2-Q3 | plant curtailment from energy prices |
| S2 Region loss | all R1 suppliers unavailable Q2-Q4 | export restriction / sanctions on a major exporter |
| S3 Multi-outage | 30 % of primaries unavailable in Q3 | peak-season logistics disruption |
| S4 Compound | S1 + S2 + S3 together | successive, overlapping shocks |

## Model (model.lp)

| Requirement (Section 3) | ASP rule |
|---|---|
| Effective capacity K x r x a (3.2.1) | `keff/3` from `remaining/4` of the active scenario |
| Supplier eligibility e_i >= E_min, g_i >= G_min (3.2.2) | `eligible/1` |
| Order allocation within effective capacity (3.2.3) | `q(I,T,L)`: level L of N (N = 2: half or full) |
| Demand met, over-supply at most 5 % (3.2.3) | integrity constraints on `#sum` of quantities |
| Backups only for a real shortage, primaries first (3.2.4) | `shortage/1`, `backup_used/1` |
| Budget C_t <= M_t (3.2.5) | integrity constraint on `#sum` of cost |
| Supplier switching <= S_max (3.2.6) | `switch/2`, `#count` |
| Order-allocation variation <= V_max (3.2.6) | `dq/3`, `#sum` |
| Rolling re-planning, past decisions fixed (3.2.8) | `fix/3` |

Differences from Section 3 as first written (found in testing): the backup trigger uses the capacity of all
available eligible primaries (as in Patil & Fatahi Valilai), not only the selected ones; backups are used only after
all available primaries are ordered in full; supply may exceed demand by at most 5 %.

## Experiments
A. F_s per scenario with the whole horizon known. B. Binding requirement when infeasible (rules switched off one at a time,
then in pairs). C. Rolling re-planning: each quarter decided when its disruption becomes known. D. Thresholds by repeated
feasibility checks (smallest S_max, V_max, budget factor; largest demand factor). E. Verification (a backup forced into a
quarter without shortage must be infeasible). F. Sensitivity to the ESG minimum and the budget.

## Citation

If you use this dataset or model, please cite this repository (see `CITATION.cff`) and the work it builds on:

Patil, O. V., & Fatahi Valilai, O. (2026). A logic-driven integrated system for resilient and sustainable supplier
selection in supply chains. *Engineering Applications of Artificial Intelligence*, 182, 115955.
https://doi.org/10.1016/j.engappai.2026.115955 . Dataset: https://doi.org/10.6084/m9.figshare.31305760

## Licence

Code: MIT licence (see `LICENSE`). Data (`dataset_*.xlsx`, `instance_*.lp`, result files): CC BY 4.0.
All data is synthetic; it contains no real supplier or company information.
