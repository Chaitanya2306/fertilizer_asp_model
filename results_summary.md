# Results: feasibility-based multi-period fertilizer procurement

Policy: S_max = 10% of primaries per quarter change, V_max = 40% of total demand; budget M_t = 1.15 x D_t x mean primary price; per-supplier ESG minimum 40; order levels half / full effective capacity; over-supply <= 5%.

## Table A. Feasibility per scenario (all four quarters planned with the scenario known)

| Scale | Scenario | F_s (no stability limits) | F_s (stability policy) | Binding requirement | Backups per quarter | Budget use per quarter (%) | SS | OAV (t) | Solve time (s) |
|---|---|---|---|---|---|---|---|---|---|
| 100 | S0 Normal | 1 | 1 | - | 0/0/0/0 | 88.8/84.6/85.0/89.1 | 30 | 6921 | 0.05 |
| 100 | S1 Partial | 1 | 1 | - | 0/0/0/0 | 90.0/86.5/86.0/88.1 | 30 | 7060 | 0.057 |
| 100 | S2 Region loss | 1 | 1 | - | 0/7/13/0 | 91.0/99.1/98.4/92.8 | 30 | 7033 | 0.113 |
| 100 | S3 Multi-outage | 1 | 1 | - | 0/0/5/0 | 88.7/85.2/88.9/84.7 | 30 | 13044 | 0.242 |
| 100 | S4 Compound | 0 | 0 | trigger+budget | - | - | - | - | 0.141 |
| 500 | S0 Normal | 1 | 1 | - | 0/0/0/0 | 88.9/84.8/84.8/89.3 | 150 | 34082 | 0.688 |
| 500 | S1 Partial | 1 | 1 | - | 0/0/0/0 | 89.3/84.7/84.7/89.0 | 150 | 34160 | 0.669 |
| 500 | S2 Region loss | 1 | 1 | - | 0/24/42/0 | 92.9/99.9/98.3/89.0 | 149 | 37716 | 0.229 |
| 500 | S3 Multi-outage | 1 | 1 | - | 0/0/34/0 | 88.7/84.9/90.9/89.1 | 150 | 36444 | 0.387 |
| 500 | S4 Compound | 0 | 0 | trigger+budget | - | - | - | - | 0.192 |
| 1000 | S0 Normal | 1 | 1 | - | 0/0/0/0 | 88.7/84.6/84.5/88.8 | 300 | 66651 | 1.865 |
| 1000 | S1 Partial | 1 | 1 | - | 0/0/0/0 | 88.5/84.6/84.7/88.8 | 300 | 66868 | 3.619 |
| 1000 | S2 Region loss | 1 | 1 | - | 0/33/69/0 | 89.0/97.3/96.4/89.0 | 300 | 73593 | 0.686 |
| 1000 | S3 Multi-outage | 1 | 1 | - | 0/0/70/0 | 89.6/85.1/91.5/89.7 | 300 | 72952 | 1.189 |
| 1000 | S4 Compound | 0 | 0 | trigger+budget, budget+variation | - | - | - | - | 0.568 |

## Table B. Rolling re-planning (each quarter decided when its disruption becomes known; past decisions fixed)

| Scale | Scenario | Stability policy | Policy S_max | Switches needed (approx.) |
|---|---|---|---|---|
| 100 | S0 Normal | feasible | 30 | 0 |
| 100 | S1 Partial | feasible | 30 | 20 |
| 100 | S2 Region loss | fails in Q2 | 30 | 80 |
| 100 | S3 Multi-outage | fails in Q3 | 30 | 62 |
| 100 | S4 Compound | fails in Q2 | 30 | - |
| 500 | S0 Normal | feasible | 150 | 0 |
| 500 | S1 Partial | feasible | 150 | 58 |
| 500 | S2 Region loss | fails in Q2 | 150 | 409 |
| 500 | S3 Multi-outage | fails in Q3 | 150 | 341 |
| 500 | S4 Compound | fails in Q2 | 150 | - |
| 1000 | S0 Normal | feasible | 300 | 0 |
| 1000 | S1 Partial | feasible | 300 | 188 |
| 1000 | S2 Region loss | fails in Q2 | 300 | 789 |
| 1000 | S3 Multi-outage | fails in Q3 | 300 | 621 |
| 1000 | S4 Compound | fails in Q2 | 300 | - |

## Table C. Thresholds found by repeated feasibility checks (no optimisation)

| Scale | Scenario | Smallest S_max | Smallest V_max (t) | Smallest budget factor (x M_t) | Largest demand factor (x D_t) |
|---|---|---|---|---|---|
| 100 | S0 Normal | 0 | 6781 | 0.827 | 1.887 |
| 100 | S1 Partial | 0 | 6781 | 0.843 | 1.742 |
| 100 | S2 Region loss | 0 | 6781 | 0.964 | 1.429 |
| 100 | S3 Multi-outage | 0 | 6781 | 0.877 | 1.548 |
| 100 | S4 Compound | - | - | 1.092 | 1.159 |
| 500 | S0 Normal | 0 | 33680 | 0.817 | 1.862 |
| 500 | S1 Partial | 0 | 33680 | 0.829 | 1.741 |
| 500 | S2 Region loss | 0 | 33680 | 0.953 | 1.418 |
| 500 | S3 Multi-outage | 0 | 33680 | 0.889 | 1.491 |
| 500 | S4 Compound | - | - | 1.109 | 1.103 |
| 1000 | S0 Normal | 0 | 66234 | 0.817 | 1.888 |
| 1000 | S1 Partial | 0 | 66234 | 0.830 | 1.760 |
| 1000 | S2 Region loss | 0 | 66234 | 0.943 | 1.469 |
| 1000 | S3 Multi-outage | 1 | 66628 | 0.894 | 1.511 |
| 1000 | S4 Compound | - | - | 1.082 | 1.164 |

## Table D. Sensitivity

**100 suppliers.** ESG minimum (feasible?): S0: 30->1, 40->1, 45->1, 50->1, 55->1, 60->0; S2: 30->1, 40->1, 45->1, 50->0, 55->0, 60->0. Budget factor: S0: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S1: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S2: 0.95->0, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S3: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S4: 0.95->0, 1.0->0, 1.05->0, 1.1->1, 1.15->1, 1.2->1, 1.3->1.

**500 suppliers.** ESG minimum (feasible?): S0: 30->1, 40->1, 45->1, 50->1, 55->1, 60->0; S2: 30->1, 40->1, 45->1, 50->0, 55->0, 60->0. Budget factor: S0: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S1: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S2: 0.95->0, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S3: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S4: 0.95->0, 1.0->0, 1.05->0, 1.1->0, 1.15->1, 1.2->1, 1.3->1.

**1000 suppliers.** ESG minimum (feasible?): S0: 30->1, 40->1, 45->1, 50->1, 55->1, 60->0; S2: 30->1, 40->1, 45->1, 50->0, 55->0, 60->0. Budget factor: S0: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S1: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S2: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S3: 0.95->1, 1.0->1, 1.05->1, 1.1->1, 1.15->1, 1.2->1, 1.3->1; S4: 0.95->0, 1.0->0, 1.05->0, 1.1->1, 1.15->1, 1.2->1, 1.3->1.

## Verification

- 100 suppliers: backup forced into a quarter without shortage is infeasible in 5/5 scenarios (expected all).
- 500 suppliers: backup forced into a quarter without shortage is infeasible in 5/5 scenarios (expected all).
- 1000 suppliers: backup forced into a quarter without shortage is infeasible in 5/5 scenarios (expected all).
