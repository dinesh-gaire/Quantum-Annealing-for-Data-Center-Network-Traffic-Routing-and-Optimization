# step4_solve_qa.py
# Step 5: Solve QUBO using neal (Simulated Annealing)

import neal
import numpy as np
from step1_network import build_dcn_topology, define_flows
from step2_paths import (generate_all_candidate_paths,
                          build_link_path_index)
from step3_qubo import build_qubo, build_variable_index


def solve_with_sa(Q_dict, num_reads=2000):
    """
    Solve the QUBO using D-Wave's Simulated Annealing (neal).
    
    num_reads: how many independent SA runs to perform.
               More runs = better chance of finding global minimum.
               2000 is good for small problems.
    
    Returns the best sample found (dict: variable_index -> 0 or 1)
    and the full sample set.
    """
    
    sampler   = neal.SimulatedAnnealingSampler()
    sampleset = sampler.sample_qubo(Q_dict, num_reads=num_reads,
                                     num_sweeps=1000)
    
    # .first gives the sample with lowest energy
    best_sample = sampleset.first.sample
    best_energy = sampleset.first.energy
    
    return best_sample, best_energy, sampleset



if __name__ == '__main__':
    
    # Build everything
    G               = build_dcn_topology()
    flows           = define_flows()
    candidate_paths = generate_all_candidate_paths(G, flows, k=3)
    link_index      = build_link_path_index(candidate_paths)
    
    Q, Q_dict, var_index, var_list, lam = build_qubo(
        G, flows, candidate_paths, link_index
    )
    
    # ── Solve with Simulated Annealing ────────────────────────────────────
    print("\nSolving with Simulated Annealing (neal)...")
    best_sample, best_energy, sampleset = solve_with_sa(Q_dict,
                                                         num_reads=2000)
    
    print(f"  Best energy found : {best_energy:.4f}")
    print(f"  Total SA runs     : {len(list(sampleset.samples()))}")
    
    