# step3_qubo.py
# Step 4: Build the QUBO matrix from flows and candidate paths

import numpy as np
from step1_network import build_dcn_topology, define_flows
from step2_paths import (generate_all_candidate_paths,
                          build_link_path_index)


def build_variable_index(candidate_paths):
    """
    Assign a unique integer index to each (flow_id, path_idx) pair.
    This index is the position of the binary variable in the QUBO.
    
    Example with 4 flows, 3 paths each → 12 variables total.
    
    var_index[(flow_id, path_idx)] = integer_index
    var_list[integer_index]        = (flow_id, path_idx)
    """
    
    var_index = {}
    var_list  = []
    
    for fid in sorted(candidate_paths.keys()):
        for p_idx in range(len(candidate_paths[fid])):
            idx = len(var_list)
            var_index[(fid, p_idx)] = idx
            var_list.append((fid, p_idx))
    
    return var_index, var_list


def build_qubo(G, flows, candidate_paths, link_index,
               lambda_penalty=None):
    """
    Build the QUBO matrix Q.
    
    The full QUBO = Congestion Objective + lambda * Constraint Penalties
    
    ── PART 1: Congestion Objective ──────────────────────────────────────
    For each link l, the load is:
        L_l = sum over all (f,p) that use link l of: x_{f,p} * demand_f
    
    We minimize sum over all links of L_l^2 (penalizes overloaded links).
    
    Expanding L_l^2:
        L_l^2 = (sum_i d_i * x_i)^2
              = sum_i (d_i^2 * x_i^2) + 2 * sum_{i<j} (d_i * d_j * x_i * x_j)
    
    Since x_i^2 = x_i for binary:
        = sum_i (d_i^2 * x_i) + 2 * sum_{i<j} (d_i * d_j * x_i * x_j)
    
    Normalized by link capacity squared to make links comparable.
    
    ── PART 2: One-Hot Constraint Penalties ──────────────────────────────
    For each flow f, exactly one path must be chosen:
        sum_p x_{f,p} = 1
    
    Penalty: lambda * (sum_p x_{f,p} - 1)^2
    
    Expanding:
        = lambda * (sum_i x_i^2 + 2*sum_{i<j} x_i*x_j - 2*sum_i x_i + 1)
        = lambda * (sum_i x_i   + 2*sum_{i<j} x_i*x_j - 2*sum_i x_i + 1)
        = lambda * (-sum_i x_i  + 2*sum_{i<j} x_i*x_j + 1)
    
    The constant +1 does not affect which solution is minimum → ignore it.
    
    ── LAMBDA CHOICE ─────────────────────────────────────────────────────
    Lambda must be > max possible objective value (so constraint
    violations are always worse than any feasible solution).
    
    Max load on any link = sum of all flow demands = total_demand.
    Max objective = num_links * (total_demand / min_capacity)^2
    We set lambda = 1.5 * max_objective as a safe margin.
    """
    
    var_index, var_list = build_variable_index(candidate_paths)
    n = len(var_list)  # total number of binary variables
    
    # Initialize Q matrix as numpy array (easier to build, convert later)
    Q = np.zeros((n, n))
    
    # ── PART 1: Build congestion objective terms ───────────────────────────
    
    total_demand = sum(f['demand'] for f in flows)
    
    # Make a demand lookup: flow_id -> demand
    demand = {f['id']: f['demand'] for f in flows}
    
    for link, users in link_index.items():
        # Get this link's capacity
        u_node, v_node = tuple(link)
        cap = G[u_node][v_node]['capacity']
        
        # users = list of (flow_id, path_idx) that use this link
        # For each pair of users (including self-pairs), add contribution
        
        for i_idx, (fi, pi) in enumerate(users):
            for j_idx, (fj, pj) in enumerate(users):
                
                var_i = var_index[(fi, pi)]
                var_j = var_index[(fj, pj)]
                
                d_i = demand[fi]
                d_j = demand[fj]
                
                # Normalized contribution: d_i * d_j / cap^2
                contribution = (d_i * d_j) / (cap ** 2)
                
                if var_i == var_j:
                    # Diagonal (self) term: d_i^2 / cap^2 * x_i
                    Q[var_i][var_i] += contribution
                else:
                    # Off-diagonal: use upper triangle only
                    # Add to both (i,j) positions — we will symmetrize later
                    # but for QUBO upper triangle: add to min,max
                    r = min(var_i, var_j)
                    c = max(var_i, var_j)
                    Q[r][c] += contribution  # will multiply by 2 below
    
    # The cross terms (i≠j) from expanding L^2 have a factor of 2
    # We already added once above, multiply upper triangle off-diagonals by 2
    for r in range(n):
        for c in range(r + 1, n):
            Q[r][c] *= 2
    
    # ── Compute max possible objective for lambda choice ──────────────────
    
    if lambda_penalty is None:
        # Safe automatic choice
        max_obj = 0
        for link, users in link_index.items():
            u_node, v_node = tuple(link)
            cap = G[u_node][v_node]['capacity']
            max_link_load = sum(demand[fi] for (fi, _) in users)
            max_obj += (max_link_load / cap) ** 2
        lambda_penalty = 1.5 * max_obj
        print(f"  Auto-selected lambda = {lambda_penalty:.4f}")
    
    # ── PART 2: Add one-hot constraint penalty terms ───────────────────────
    
    # Group variables by flow
    flow_vars = {}
    for fid in sorted(candidate_paths.keys()):
        flow_vars[fid] = [var_index[(fid, p_idx)]
                          for p_idx in range(len(candidate_paths[fid]))]
    
    for fid, var_indices in flow_vars.items():
        
        # Diagonal penalty: -lambda * x_i for each variable in this flow
        for vi in var_indices:
            Q[vi][vi] -= lambda_penalty
        
        # Off-diagonal penalty: +2*lambda * x_i * x_j for each pair
        for a in range(len(var_indices)):
            for b in range(a + 1, len(var_indices)):
                vi = var_indices[a]
                vj = var_indices[b]
                r  = min(vi, vj)
                c  = max(vi, vj)
                Q[r][c] += 2 * lambda_penalty
    
    # ── Convert Q matrix to dictionary format (required by neal/D-Wave) ───
    
    Q_dict = {}
    for r in range(n):
        for c in range(r, n):  # upper triangle + diagonal
            if Q[r][c] != 0:
                Q_dict[(r, c)] = Q[r][c]
    
    return Q, Q_dict, var_index, var_list, lambda_penalty


def print_qubo_info(Q, var_list, lambda_penalty):
    """Print QUBO matrix and variable information."""
    
    n = len(var_list)
    
    print("=" * 60)
    print("QUBO FORMULATION")
    print("=" * 60)
    print(f"Number of binary variables: {n}")
    print(f"Penalty coefficient lambda: {lambda_penalty:.4f}")
    print(f"\nVariable mapping:")
    for idx, (fid, pid) in enumerate(var_list):
        print(f"  x[{idx}] = (Flow {fid}, Path {pid})")
    
    print(f"\nQUBO Matrix Q ({n}x{n}) — upper triangle:")
    print("     ", end="")
    for i in range(n):
        print(f"  x{i:02d}", end="")
    print()
    
    for r in range(n):
        print(f"x{r:02d} |", end="")
        for c in range(n):
            if c < r:
                print(f"      ", end="")
            else:
                val = Q[r][c]
                print(f" {val:5.2f}", end="")
        print()
    
    print(f"\nNon-zero entries: {np.count_nonzero(Q)}")


if __name__ == '__main__':
    
    G               = build_dcn_topology()
    flows           = define_flows()
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    link_index      = build_link_path_index(candidate_paths)
    
    print("Building QUBO matrix...")
    Q, Q_dict, var_index, var_list, lam = build_qubo(
        G, flows, candidate_paths, link_index
    )
    
    print_qubo_info(Q, var_list, lam)