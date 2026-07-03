# dcn_qubo.py   (Architecture layer 3: QUBO formulation engine)
# -----------------------------------------------------------------------------
# Binary variable  x_{f,p} = 1  if flow f is routed on candidate path p.
#
# Objective (congestion):
#     C(x) = sum over directed fabric links l of ( L_l / c_l )^2
#     L_l  = sum over (f,p) using l of  d_f * x_{f,p}
#   Expanding the square and using x^2 = x for binary variables:
#     C(x) = sum_l (1/c_l^2) [ sum_i d_i^2 x_i  +  2 sum_{i<j} d_i d_j x_i x_j ]
#
# One-hot constraint for each flow f:  sum_p x_{f,p} = 1, as the penalty
#     lambda (sum_p x_{f,p} - 1)^2  =  lambda ( -sum_p x_{f,p}
#                                       + 2 sum_{p<p'} x_{f,p} x_{f,p'} ) + lambda
#   The constant lambda is dropped. For any feasible assignment the QUBO energy
#   is therefore   E(x) = C(x) - lambda * (number of flows).
#
# Lambda selection (two modes):
#   'tight'        : lambda just above the largest congestion increase that a
#                    single flow could avoid by switching all its paths off.
#   'conservative' : 1.5 x the sum over links of (total demand that could use
#                    the link / capacity)^2, a loose upper bound.
# -----------------------------------------------------------------------------

import numpy as np
from collections import defaultdict


def build_variable_index(cands):
    var_index, var_list = {}, []
    for fid in sorted(cands):
        for pidx in range(len(cands[fid])):
            var_index[(fid, pidx)] = len(var_list)
            var_list.append((fid, pidx))
    return var_index, var_list


def build_qubo(G, flows, cands, lambda_mode='tight', lambda_value=None):
    demand = {f['id']: f['demand'] for f in flows}
    var_index, var_list = build_variable_index(cands)
    n = len(var_list)
    d = np.array([demand[fid] for fid, _ in var_list])

    link_vars = defaultdict(list)
    link_flows = defaultdict(set)
    for (fid, pidx), v in var_index.items():
        for l in cands[fid][pidx]['fabric_links']:
            link_vars[l].append(v)
            link_flows[l].add(fid)

    Q = np.zeros((n, n))                       # upper-triangular accumulation
    for l, users in link_vars.items():
        s = 1.0 / G[l[0]][l[1]]['capacity'] ** 2
        for a, i in enumerate(users):
            Q[i, i] += s * d[i] ** 2
            for j in users[a + 1:]:
                r, c = (i, j) if i < j else (j, i)
                Q[r, c] += 2.0 * s * d[i] * d[j]
    Q_obj = Q.copy()