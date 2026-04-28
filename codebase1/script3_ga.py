import copy
import random

def calculate_fitness(schedule, instance):
    """
    Evaluates soft constraints. 
    A lower score means a better schedule.
    """
    penalty = 0
    slots_per_day = 8
    
    for g_id, g_courses in instance["groups"].items():
        days = {}
        for c_id in g_courses:
            t, r = schedule[c_id]
            day = t // slots_per_day
            days.setdefault(day, []).append(r)
            
        # Penalize room instability: add 10 points for every extra room used on the same day [cite: 44, 46]
        for r_list in days.values():
            penalty += (len(set(r_list)) - 1) * 10 
            
    return penalty

def is_valid_move(schedule, instance, course_id, new_timeslot, new_room):
    """
    Check-and-repair strategy to enforce hard constraints during mutation[cite: 80, 81].
    """
    courses = instance["courses"]
    rooms = instance["rooms"]
    
    # Check 1: Room Capacity [cite: 37]
    req_cap = courses[course_id]["required_capacity"]
    room_cap = next((r["capacity"] for r in rooms if r["id"] == new_room), 0)
    if room_cap < req_cap: 
        return False
    
    # Check 2: Overlaps
    for c_id, (t, r) in schedule.items():
        if c_id == course_id: 
            continue
        
        # Room conflict: No room can host more than one event at the same time [cite: 36]
        if t == new_timeslot and r == new_room: 
            return False
        
        # Teacher conflict: No teacher can be assigned to two events in the same period [cite: 34]
        if t == new_timeslot and courses[c_id]["teacher_id"] == courses[course_id]["teacher_id"]: 
            return False
        
        # Student Group conflict: Courses sharing students cannot overlap [cite: 38]
        c1_groups = set(courses[course_id]["groups"])
        c2_groups = set(courses[c_id]["groups"])
        if t == new_timeslot and c1_groups.intersection(c2_groups): 
            return False
            
    return True

def run_ga(instance, s0, pop_size=50, generations=100, mutation_rate=0.2):
    """
    Main Genetic Algorithm loop optimizing for soft constraints.
    """
    # Initialize Population (Seed with S0) [cite: 59, 60]
    population = [copy.deepcopy(s0) for _ in range(pop_size)]
    best_sch = copy.deepcopy(s0)
    best_fit = calculate_fitness(s0, instance)

    num_timeslots = instance["metadata"]["num_timeslots"]
    num_rooms = instance["metadata"]["num_rooms"]

    for gen in range(generations):
        new_population = []
        
        # Elitism: Copy the top individual unchanged to the next generation 
        new_population.append(copy.deepcopy(best_sch))
        
        while len(new_population) < pop_size:
            # Tournament Selection: Pick 3 random individuals, choose the best [cite: 68]
            tournament = random.sample(population, 3)
            parent = min(tournament, key=lambda sch: calculate_fitness(sch, instance))
            child = copy.deepcopy(parent)
            
            # Mutation Operator [cite: 74, 75]
            if random.random() < mutation_rate:
                c_id = random.choice(list(child.keys()))
                new_t = random.randint(0, num_timeslots - 1)
                new_r = random.randint(0, num_rooms - 1)
                
                # Enforce feasibility 
                if is_valid_move(child, instance, c_id, new_t, new_r):
                    child[c_id] = (new_t, new_r)
            
            new_population.append(child)
            
        population = new_population
        
        # Evaluate current generation
        current_best = min(population, key=lambda sch: calculate_fitness(sch, instance))
        current_fitness = calculate_fitness(current_best, instance)
        
        # Update global best
        if current_fitness < best_fit:
            best_fit = current_fitness
            best_sch = copy.deepcopy(current_best)

    return best_sch