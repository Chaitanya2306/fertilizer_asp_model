% =====================================================================
% model.lp - feasibility-based multi-period fertilizer procurement (ASP)
% Research project Section 3; built on Patil & Fatahi Valilai (2026).
%
% NO #minimize / #maximize: clingo only decides whether at least one
% procurement configuration satisfies every enabled requirement.
%   answer set     -> F_s = 1 (feasible)
%   UNSATISFIABLE  -> F_s = 0 (infeasible); run_experiments.py then
%                     switches requirements off one at a time to name
%                     the requirement that prevents feasibility.
%
% Instance facts (instance_<n>.lp): period/1, primary/1, backup/1,
%   cap/2, env/2, soc/2, cost(I,T,C), emin/1, gmin/1,
%   remaining(I,T,S,Pct) = remaining capacity in % under scenario S.
% Run facts (added by run_experiments.py): active(S), dem(T,D),
%   bud(T,M), lots(N), delta(Pct), smax(X), vmax(X), enable(Rule).
%
% Quantities are discretised (Sec. 3.2.7): supplier I orders level L in
% 1..N of its effective capacity in period T, q = K_eff * L / N.
% All quantity terms below are therefore scaled by N (integers only).
% =====================================================================

supplier(I) :- primary(I).
supplier(I) :- backup(I).

% --- Effective capacity K_eff = K * r * a (Sec. 3.2.1) -----------------
reduced(I,T)  :- active(S), remaining(I,T,S,_).
keff(I,T,K*P/100) :- cap(I,K), active(S), remaining(I,T,S,P).
keff(I,T,K)   :- cap(I,K), period(T), not reduced(I,T).

% --- Supplier eligibility: e_i >= E_min, g_i >= G_min (Sec. 3.2.2) ------
eligible(I) :- supplier(I), not enable(eligibility).
eligible(I) :- supplier(I), enable(eligibility), env(I,E), soc(I,G),
               emin(EM), gmin(GM), E >= EM, G >= GM.
avail(I,T)  :- eligible(I), keff(I,T,K), K > 0.

% --- Selection and order allocation (Sec. 3.2.2-3.2.3) -----------------
lvl(1..N) :- lots(N).
{ q(I,T,L) : lvl(L) } 1 :- avail(I,T).     % at most one order level
sel(I,T)  :- q(I,T,_).                     % x_it (primary) / b_it (backup)
qty(I,T,K*L) :- q(I,T,L), keff(I,T,K).     % N * q_it
qty(I,T,0)   :- supplier(I), period(T), not sel(I,T).

% --- Demand feasibility (Sec. 3.2.3) ------------------------------------
:- dem(T,D), lots(N), #sum{ Q,I : qty(I,T,Q) } < N*D.
% no over-supply beyond delta % of demand
:- enable(oversupply), dem(T,D), lots(N), delta(X),
   #sum{ Q,I : qty(I,T,Q) } > N*D + N*D*X/100.

% --- Conditional backup sourcing (Sec. 3.2.4) ---------------------------
% shortage: effective capacity of all available eligible primaries < demand
avail_cap(T,A) :- period(T), A = #sum{ K,S : primary(S), avail(S,T), keff(S,T,K) }.
shortage(T)    :- avail_cap(T,A), dem(T,D), A < D.
:- enable(trigger), backup(B), sel(B,T), not shortage(T).
% primaries first: if a backup is used, every available primary is ordered in full
backup_used(T) :- backup(B), sel(B,T).
:- enable(trigger), backup_used(T), primary(S), avail(S,T), lots(N), not q(S,T,N).

% --- Budget feasibility C_t <= M_t (Sec. 3.2.5) -------------------------
:- enable(budget), bud(T,M), lots(N),
   #sum{ C*Q,I : qty(I,T,Q), cost(I,T,C) } > N*M.

% --- Supplier-selection stability (Sec. 3.2.6) --------------------------
switch(S,T) :- primary(S), period(T), period(T-1), sel(S,T), not sel(S,T-1).
switch(S,T) :- primary(S), period(T), period(T-1), sel(S,T-1), not sel(S,T).
:- enable(switch), smax(X), #count{ S,T : switch(S,T) } > X.

% --- Order-allocation stability (Sec. 3.2.6) ----------------------------
dq(I,T,V) :- qty(I,T,A), qty(I,T-1,A0), period(T-1), A != A0, V = |A-A0|.
:- enable(variation), vmax(X), lots(N), #sum{ V,I,T : dq(I,T,V) } > N*X.

% --- Rolling re-planning (Sec. 3.2.8): decisions of past periods stay fixed
:- fix(I,T,L), L > 0, not q(I,T,L).
:- fix(I,T,0), sel(I,T).

% --- Verification hook: a backup in a period without shortage ------------
:- enable(force_backup_without_shortage),
   not 1 { sel(B,T) : backup(B), period(T), not shortage(T) }.

#show q/3.
#show shortage/1.
