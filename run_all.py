# run_all.py — runs the entire pipeline in sequence

print("=" * 60)
print("QUANTUM ANNEALING DCN ROUTING — PROTOTYPE")
print("=" * 60)

print("\nStep 1-2: Building network and defining flows...")
from step1_network import build_dcn_topology, define_flows

print("Step 3: Generating candidate paths...")
from step2_paths import (generate_all_candidate_paths,
                          build_link_path_index)

print("Step 4: Building QUBO matrix...")
from step3_qubo import build_qubo

print("Steps 5-7: Solving and comparing...")
# This imports and runs everything
exec(open('step5_compare.py').read())