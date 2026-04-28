import os, csv, time, json
from script2 import solve_timetabling_cp
from script3_ga import run_ga, calculate_fitness
from script4_ts import run_tabu_search

def run_full_ablation():
    os.makedirs("results", exist_ok=True)
    results_file = "results/ablation_results.csv"
    
    with open(results_file, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Instance", "Family", "CP_Penalty", "Path_A_Penalty(Full)", "Path_B_Penalty(TS_Only)", "Advantage_of_GA"])

        for filename in sorted(os.listdir("data/instances")):
            if not filename.endswith(".json"): continue
            path = f"data/instances/{filename}"
            family = filename.split("_")[0]
            print(f"\n========================================")
            print(f"Ablation Test: {filename}...")
            
            # Phase 1: CP Solver
            s0_list = solve_timetabling_cp(path)
            if not s0_list: 
                print("CP Failed. Skipping.")
                continue

            with open(path, 'r') as fi: inst = json.load(fi)
            s0_dict = {i["course"]: (i["timeslot"], i["room"]) for i in s0_list}
            p0 = calculate_fitness(s0_dict, inst)

            # PATH A: Full Pipeline (CP -> GA -> TS)
            s_ga = run_ga(inst, s0_dict, generations=50)
            s_final_a = run_tabu_search(inst, s_ga, max_iterations=200)
            pen_a = calculate_fitness(s_final_a, inst)

            # PATH B: TS Only (CP -> TS)
            # Giving TS 250 iterations to compensate for the missing GA time
            s_final_b = run_tabu_search(inst, s0_dict, max_iterations=250) 
            pen_b = calculate_fitness(s_final_b, inst)
            
            # Calculate advantage (Positive means GA helped, Negative means TS alone was better)
            ga_advantage = pen_b - pen_a

            print(f"  -> Path A (Full) Penalty: {pen_a}")
            print(f"  -> Path B (TS Only) Penalty: {pen_b}")
            print(f"  -> GA Advantage: {ga_advantage} points")

            writer.writerow([filename, family, p0, pen_a, pen_b, ga_advantage])
            f.flush()
            
    print(f"\nFull Ablation Study Complete! Check {results_file}")

if __name__ == "__main__":
    run_full_ablation()