import json, copy, random
import matplotlib.pyplot as plt
from script2 import solve_timetabling_cp
from script3_ga import calculate_fitness, is_valid_move

def get_convergence_data(path):
    with open(path, 'r') as fi: inst = json.load(fi)
    
    # 1. CP Phase
    print("Running CP...")
    s0_list = solve_timetabling_cp(path)
    s0 = {i["course"]: (i["timeslot"], i["room"]) for i in s0_list}
    
    history = [calculate_fitness(s0, inst)]
    
    # 2. GA Phase (with tracking)
    print("Running GA...")
    pop = [copy.deepcopy(s0) for _ in range(50)]
    best_sch = copy.deepcopy(s0)
    best_fit = history[0]
    
    for _ in range(50): # 50 Generations
        new_pop = [copy.deepcopy(best_sch)]
        while len(new_pop) < 50:
            parent = min(random.sample(pop, 3), key=lambda s: calculate_fitness(s, inst))
            child = copy.deepcopy(parent)
            if random.random() < 0.2:
                c_id = random.choice(list(child.keys()))
                new_t = random.randint(0, inst["metadata"]["num_timeslots"] - 1)
                new_r = random.randint(0, inst["metadata"]["num_rooms"] - 1)
                if is_valid_move(child, inst, c_id, new_t, new_r):
                    child[c_id] = (new_t, new_r)
            new_pop.append(child)
        pop = new_pop
        current_best = min(pop, key=lambda s: calculate_fitness(s, inst))
        best_fit = min(best_fit, calculate_fitness(current_best, inst))
        best_sch = current_best if best_fit == calculate_fitness(current_best, inst) else best_sch
        history.append(best_fit)

    # 3. TS Phase (with tracking)
    print("Running TS...")
    current_schedule = copy.deepcopy(best_sch)
    tabu_list = []
    
    for _ in range(100): # 100 Iterations
        best_neighbor, best_neighbor_fit, best_move = None, float('inf'), None
        for _ in range(30):
            c_id = random.choice(list(current_schedule.keys()))
            original_t, original_r = current_schedule[c_id]
            new_t = random.randint(0, inst["metadata"]["num_timeslots"] - 1)
            new_r = random.randint(0, inst["metadata"]["num_rooms"] - 1)
            
            if (new_t, new_r) != (original_t, original_r) and is_valid_move(current_schedule, inst, c_id, new_t, new_r):
                neighbor = copy.deepcopy(current_schedule)
                neighbor[c_id] = (new_t, new_r)
                fit = calculate_fitness(neighbor, inst)
                
                if not ((c_id, original_t, original_r) in tabu_list) or fit < best_fit:
                    if fit < best_neighbor_fit:
                        best_neighbor_fit, best_neighbor, best_move = fit, neighbor, (c_id, original_t, original_r)
        
        if best_neighbor:
            current_schedule = best_neighbor
            best_fit = min(best_fit, best_neighbor_fit)
            tabu_list.append(best_move)
            if len(tabu_list) > 10: tabu_list.pop(0)
            
        history.append(best_fit)
        
    return history

if __name__ == "__main__":
    # Generate data
    history = get_convergence_data("data/instances/ITC2007_comp01.json")
    
    # Plotting
    plt.figure(figsize=(10, 6))
    plt.plot(range(len(history)), history, color='b', linewidth=2, label="Best Penalty Score")
    
    # Add vertical line to show where GA ends and TS begins
    plt.axvline(x=50, color='r', linestyle='--', label="Transition (GA -> TS)")
    
    plt.title("Optimization Convergence of CP+GA+TS Hybrid Framework (ITC2007)", fontsize=14)
    plt.xlabel("Optimization Steps (Generations + TS Iterations)", fontsize=12)
    plt.ylabel("Soft Constraint Penalty Score", fontsize=12)
    plt.grid(True, linestyle=':', alpha=0.7)
    plt.legend()
    
    plt.tight_layout()
    plt.savefig("convergence_plot.png", dpi=300)
    print("\nSaved plot as convergence_plot.png! Drop this into your paper.")