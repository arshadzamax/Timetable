import copy
import random
from script3_ga import calculate_fitness, is_valid_move

def run_tabu_search(instance, initial_schedule, max_iterations=200, tabu_tenure=10):
    current_schedule = copy.deepcopy(initial_schedule)
    best_sch = copy.deepcopy(initial_schedule)
    
    current_fit = calculate_fitness(current_schedule, instance)
    best_fit = current_fit
    tabu_list = [] 
    
    num_timeslots = instance["metadata"]["num_timeslots"]
    num_rooms = instance["metadata"]["num_rooms"]
    
    for _ in range(max_iterations):
        best_neighbor = None
        best_neighbor_fit = float('inf')
        best_move = None
        
        # Check 50 random neighborhood moves
        for _ in range(50):
            c_id = random.choice(list(current_schedule.keys()))
            original_t, original_r = current_schedule[c_id]
            
            new_t = random.randint(0, num_timeslots - 1)
            new_r = random.randint(0, num_rooms - 1)
            
            if (new_t, new_r) == (original_t, original_r):
                continue
                
            if is_valid_move(current_schedule, instance, c_id, new_t, new_r):
                neighbor_schedule = copy.deepcopy(current_schedule)
                neighbor_schedule[c_id] = (new_t, new_r)
                neighbor_fit = calculate_fitness(neighbor_schedule, instance)
                
                reversal_move = (c_id, original_t, original_r)
                is_tabu = reversal_move in tabu_list
                meets_aspiration = neighbor_fit < best_fit
                
                if not is_tabu or meets_aspiration:
                    if neighbor_fit < best_neighbor_fit:
                        best_neighbor_fit = neighbor_fit
                        best_neighbor = neighbor_schedule
                        best_move = reversal_move
                        
        if best_neighbor is None:
            break
            
        current_schedule = best_neighbor
        current_fit = best_neighbor_fit
        tabu_list.append(best_move)
        
        if len(tabu_list) > tabu_tenure:
            tabu_list.pop(0) 
            
        if current_fit < best_fit:
            best_fit = current_fit
            best_sch = copy.deepcopy(current_schedule)
            
    return best_sch