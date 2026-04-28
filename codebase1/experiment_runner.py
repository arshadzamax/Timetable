import os
import csv
import time
import json
import statistics
from script2 import solve_timetabling_cp
from script3_ga import run_ga, calculate_fitness
from script4_ts import run_tabu_search

def run_evaluation():
    # Setup results directory and CSV headers
    os.makedirs("results", exist_ok=True)
    results_path = "results/experiment_results.csv"
    
    # Define the number of repetitions for statistical significance [cite: 247]
    REPETITIONS = 5 
    
    with open(results_path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "Instance", 
            "CP_Penalty", 
            "GA_Mean", "GA_StdDev", 
            "Final_Hybrid_Mean", "Final_Hybrid_StdDev", 
            "Avg_Runtime"
        ])

        # Process instances in alphabetical order for consistency
        instance_dir = "data/instances"
        for filename in sorted(os.listdir(instance_dir)):
            if not filename.endswith(".json"):
                continue
                
            path = os.path.join(instance_dir, filename)
            print(f"\n" + "="*50)
            print(f"PROCESSED INSTANCE: {filename}")
            
            # Load instance data
            with open(path, 'r') as fi:
                inst = json.load(fi)

            # Phase 1: Constraint Programming
            # CP is typically deterministic, so we run it once to get the seed S0
            print(" -> Phase 1: Running CP Solver...")
            s0_list = solve_timetabling_cp(path)
            
            if not s0_list: 
                print(f" [X] CP Solver failed for {filename}. Skipping.")
                continue

            s0_dict = {i["course"]: (i["timeslot"], i["room"]) for i in s0_list}
            p0 = calculate_fitness(s0_dict, inst)
            print(f" -> CP Seed Success! Initial Penalty (S0): {p0}")

            # Statistical Accumulators
            ga_penalties = []
            final_penalties = []
            total_runtimes = []

            # Perform 5 repetitions to capture stochastic variability 
            for rep in range(REPETITIONS):
                print(f"    [Repetition {rep+1}/{REPETITIONS}]", end=" ", flush=True)
                start_time = time.time()
                
                # Phase 2: Genetic Algorithm
                # We save the state here to compare GA-only vs. Full Hybrid
                s_ga = run_ga(inst, s0_dict, generations=50) 
                p_ga = calculate_fitness(s_ga, inst)
                ga_penalties.append(p_ga)

                # Phase 3: Tabu Search Refinement 
                s_fin = run_tabu_search(inst, s_ga) 
                p_fin = calculate_fitness(s_fin, inst)
                final_penalties.append(p_fin)
                
                total_runtimes.append(time.time() - start_time)
                print(f"Done. Final Penalty: {p_fin}")

            # Calculate Statistics
            mean_ga = round(statistics.mean(ga_penalties), 2)
            std_ga = round(statistics.stdev(ga_penalties), 2) if REPETITIONS > 1 else 0
            
            mean_final = round(statistics.mean(final_penalties), 2)
            std_final = round(statistics.stdev(final_penalties), 2) if REPETITIONS > 1 else 0
            
            avg_time = round(statistics.mean(total_runtimes), 2)

            # Log to CSV
            writer.writerow([
                filename, 
                p0, 
                mean_ga, std_ga, 
                mean_final, std_final, 
                avg_time
            ])
            f.flush() # Ensure data is written even if script crashes
            
            print(f"\nSUMMARY FOR {filename}:")
            print(f" - CP Initial: {p0}")
            print(f" - GA (No TS): {mean_ga} ± {std_ga}")
            print(f" - Full Hybrid: {mean_final} ± {std_final}")
            print(f" - Avg Runtime: {avg_time}s")

if __name__ == "__main__":
    run_evaluation()