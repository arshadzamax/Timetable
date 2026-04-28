"""
scheduler.py
------------
Three-phase hybrid timetabling algorithm:
  Phase 1 — Constraint Programming (OR-Tools)  → initial feasible solution S0
  Phase 2 — Genetic Algorithm                   → soft-constraint optimisation
  Phase 3 — Tabu Search                         → local refinement

All three phases operate on the same internal data format:

  instance = {
      "metadata":  { "num_events": int, "num_rooms": int, "num_timeslots": int },
      "events":    [ { "id": int, "teacher_id": int, "groups": [int],
                       "required_capacity": int, "original_course_idx": int } ],
      "rooms":     [ { "id": int, "capacity": int } ],
      "groups":    { str(group_id): [event_id, ...] }
  }

  schedule = { event_id: (timeslot_idx, room_idx) }

Timeslots are numbered  0 .. (NUM_DAYS * SLOTS_PER_DAY - 1)
  day_index  = timeslot_idx // SLOTS_PER_DAY
  slot_index = timeslot_idx %  SLOTS_PER_DAY
"""

import copy
import random
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

# ---------------------------------------------------------------------------
# Calendar constants (must match timetableGenerator.js in the Node backend)
# ---------------------------------------------------------------------------
SLOTS_PER_DAY: int = 6   # 09:00-10:00, 10:00-11:00, 11:15-12:15,
                          # 14:15-15:15, 15:15-16:15, 16:30-17:30
NUM_DAYS:      int = 5   # Monday → Friday
TOTAL_SLOTS:   int = SLOTS_PER_DAY * NUM_DAYS  # 30

Schedule = Dict[int, Tuple[int, int]]


# ===========================================================================
# SHARED UTILITIES
# ===========================================================================

def calculate_penalty(schedule: Schedule, instance: dict) -> int:
    """
    Evaluate soft constraints.  Lower score = better schedule.

    Current soft penalties
    ─────────────────────
    • Room instability  +10 per extra distinct room a student group uses on
                        the same day  (encourages groups to stay in one room
                        per day rather than moving around)
    • Back-to-back load +5  per gap of ≥2 slots between consecutive slots
                        for the same teacher on the same day  (encourages
                        compact teaching blocks, fewer idle periods)
    """
    penalty = 0
    groups = instance.get("groups", {})

    # --- Soft 1: room stability per group per day ---
    for _g_id, g_events in groups.items():
        days: Dict[int, List[int]] = {}
        for ev_id in g_events:
            if ev_id not in schedule:
                continue
            t, r = schedule[ev_id]
            day = t // SLOTS_PER_DAY
            days.setdefault(day, []).append(r)
        for r_list in days.values():
            penalty += (len(set(r_list)) - 1) * 10

    # --- Soft 2: compact teacher timetable ---
    events = instance.get("events", [])
    teacher_slots: Dict[int, Dict[int, List[int]]] = {}
    for ev in events:
        ev_id = ev["id"]
        if ev_id not in schedule:
            continue
        t, _ = schedule[ev_id]
        tid = ev["teacher_id"]
        day = t // SLOTS_PER_DAY
        slot = t % SLOTS_PER_DAY
        teacher_slots.setdefault(tid, {}).setdefault(day, []).append(slot)

    for tid, day_map in teacher_slots.items():
        for day, slots in day_map.items():
            if len(slots) > 1:
                slots_sorted = sorted(slots)
                for i in range(len(slots_sorted) - 1):
                    gap = slots_sorted[i + 1] - slots_sorted[i]
                    if gap >= 2:
                        penalty += 5

    return penalty


def is_feasible_move(
    schedule: Schedule,
    instance: dict,
    event_id: int,
    new_t: int,
    new_r: int,
) -> bool:
    """
    Returns True only if assigning timeslot new_t, room new_r to event_id
    violates no hard constraint:
        H1 – room occupied at new_t
        H2 – teacher occupied at new_t
        H3 – student group has another event at new_t
        H4 – room capacity sufficient
    """
    events = instance["events"]
    rooms  = instance["rooms"]

    event = next((e for e in events if e["id"] == event_id), None)
    if event is None:
        return False

    # H4 — capacity
    room = next((r for r in rooms if r["id"] == new_r), None)
    if room and room["capacity"] < event.get("required_capacity", 0):
        return False

    event_groups = set(event.get("groups", []))
    event_teacher = event.get("teacher_id")

    for other_id, (t, r) in schedule.items():
        if other_id == event_id or t != new_t:
            continue

        # H1 — room
        if r == new_r:
            return False

        other = next((e for e in events if e["id"] == other_id), None)
        if other is None:
            continue

        # H2 — teacher
        if other.get("teacher_id") == event_teacher:
            return False

        # H3 — student group overlap
        if event_groups & set(other.get("groups", [])):
            return False

    return True


# ===========================================================================
# PHASE 1 — CONSTRAINT PROGRAMMING  (OR-Tools CP-SAT)
# ===========================================================================

def solve_cp(instance: dict) -> Optional[Schedule]:
    """
    Build and solve the hard-constraint CP model.
    Returns a feasible schedule  { event_id: (timeslot, room) }
    or None if no solution is found within the time limit.
    """
    E = instance["metadata"]["num_events"]
    R = instance["metadata"]["num_rooms"]
    T = instance["metadata"]["num_timeslots"]

    events = instance["events"]
    rooms  = instance["rooms"]
    groups = instance.get("groups", {})

    model = cp_model.CpModel()

    # ── Decision variables ────────────────────────────────────────────────
    # x[e, t, r] = 1  ↔  event e is scheduled at timeslot t in room r
    x: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
    for e in range(E):
        for t in range(T):
            for r in range(R):
                x[(e, t, r)] = model.NewBoolVar(f"x_{e}_{t}_{r}")

    # ── Hard constraints ──────────────────────────────────────────────────

    # H1: Each event is scheduled exactly once
    for e in range(E):
        model.AddExactlyOne(x[(e, t, r)] for t in range(T) for r in range(R))

    # H2: Each room holds at most one event per timeslot
    for t in range(T):
        for r in range(R):
            model.AddAtMostOne(x[(e, t, r)] for e in range(E))

    # H3: Each teacher teaches at most one event per timeslot
    teacher_map: Dict[int, List[int]] = {}
    for ev in events:
        teacher_map.setdefault(ev["teacher_id"], []).append(ev["id"])

    for _tid, ev_ids in teacher_map.items():
        if len(ev_ids) > 1:
            for t in range(T):
                model.AddAtMostOne(x[(e, t, r)] for e in ev_ids for r in range(R))

    # H4: No student group attends two events at the same time
    for _g_id, g_events in groups.items():
        if len(g_events) > 1:
            for t in range(T):
                model.AddAtMostOne(x[(e, t, r)] for e in g_events for r in range(R))

    # H5: Room capacity must be sufficient (hard enforcement)
    room_caps = {r["id"]: r["capacity"] for r in rooms}
    for ev in events:
        req = ev.get("required_capacity", 0)
        e   = ev["id"]
        for t in range(T):
            for r in range(R):
                if room_caps.get(r, 0) < req:
                    model.Add(x[(e, t, r)] == 0)

    # H6: Sessions of the SAME original course must be on DIFFERENT days
    #     (avoids scheduling two lectures for the same subject on one day)
    from itertools import combinations
    orig_course_events: Dict[int, List[int]] = {}
    for ev in events:
        oc = ev.get("original_course_idx", ev["id"])
        orig_course_events.setdefault(oc, []).append(ev["id"])

    for _oc, ev_ids in orig_course_events.items():
        if len(ev_ids) > 1:
            for e1, e2 in combinations(ev_ids, 2):
                # e1 and e2 must NOT be in the same day-block
                for day in range(NUM_DAYS):
                    day_slots = range(day * SLOTS_PER_DAY, (day + 1) * SLOTS_PER_DAY)
                    # sum of all (e1,t,r) for this day ≤ 1 - (sum of e2 for this day)
                    # simpler: their day-presence vars sum ≤ 1
                    e1_day = [x[(e1, t, r)] for t in day_slots for r in range(R)]
                    e2_day = [x[(e2, t, r)] for t in day_slots for r in range(R)]
                    e1_present = model.NewBoolVar(f"e1_{e1}_day{day}")
                    e2_present = model.NewBoolVar(f"e2_{e2}_day{day}")
                    model.AddMaxEquality(e1_present, e1_day)
                    model.AddMaxEquality(e2_present, e2_day)
                    model.Add(e1_present + e2_present <= 1)

    # ── Solve ─────────────────────────────────────────────────────────────
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 120.0
    solver.parameters.num_search_workers  = 4

    status = solver.Solve(model)

    if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        result: Schedule = {}
        for (e, t, r), var in x.items():
            if solver.Value(var):
                result[e] = (t, r)
        return result

    return None


# ===========================================================================
# PHASE 2 — GENETIC ALGORITHM
# ===========================================================================

def run_genetic_algorithm(
    instance: dict,
    s0: Schedule,
    *,
    pop_size:      int   = 50,
    generations:   int   = 100,
    mutation_rate: float = 0.20,
) -> Schedule:
    """
    Optimise soft constraints via GA starting from the CP seed S0.

    Strategy
    ────────
    • Elitism      – carry the all-time best individual unchanged
    • Selection    – tournament of size 3
    • Crossover    – single-point (two parents produce one child that inherits
                     the first half of assignments from parent-1 and the second
                     half from parent-2, then repairs any hard violations
                     introduced by the splice)
    • Mutation     – randomly relocate one event; skip if move is infeasible
    """
    T = instance["metadata"]["num_timeslots"]
    R = instance["metadata"]["num_rooms"]

    population  = [copy.deepcopy(s0) for _ in range(pop_size)]
    best_sch    = copy.deepcopy(s0)
    best_fit    = calculate_penalty(s0, instance)

    for _gen in range(generations):
        new_pop = [copy.deepcopy(best_sch)]  # elitism

        while len(new_pop) < pop_size:
            # Tournament selection
            tournament = random.sample(population, min(3, len(population)))
            parent1    = min(tournament, key=lambda s: calculate_penalty(s, instance))

            # Crossover (single-point)
            tournament2 = random.sample(population, min(3, len(population)))
            parent2     = min(tournament2, key=lambda s: calculate_penalty(s, instance))

            keys  = sorted(parent1.keys())
            point = random.randint(1, len(keys) - 1)
            child = {}
            for k in keys[:point]:
                child[k] = parent1[k]
            for k in keys[point:]:
                child[k] = parent2[k]

            # Repair: resolve hard conflicts introduced by crossover
            used_slots: Dict[int, int] = {}   # timeslot → event occupying it (approx)
            for ev_id in sorted(child.keys()):
                t, r = child[ev_id]
                slot_key = t * R + r
                if slot_key in used_slots:
                    # Try to find another free slot
                    for _ in range(50):
                        nt = random.randint(0, T - 1)
                        nr = random.randint(0, R - 1)
                        if is_feasible_move(child, instance, ev_id, nt, nr):
                            child[ev_id] = (nt, nr)
                            slot_key = nt * R + nr
                            break
                used_slots[slot_key] = ev_id

            # Mutation
            if random.random() < mutation_rate:
                ev_id = random.choice(list(child.keys()))
                new_t = random.randint(0, T - 1)
                new_r = random.randint(0, R - 1)
                if is_feasible_move(child, instance, ev_id, new_t, new_r):
                    child[ev_id] = (new_t, new_r)

            new_pop.append(child)

        population = new_pop

        gen_best = min(population, key=lambda s: calculate_penalty(s, instance))
        gen_fit  = calculate_penalty(gen_best, instance)
        if gen_fit < best_fit:
            best_fit = gen_fit
            best_sch = copy.deepcopy(gen_best)

    return best_sch


# ===========================================================================
# PHASE 3 — TABU SEARCH
# ===========================================================================

def run_tabu_search(
    instance: dict,
    initial_schedule: Schedule,
    *,
    max_iterations:   int = 200,
    tabu_tenure:      int = 10,
    neighborhood_size: int = 60,
) -> Schedule:
    """
    Refine the GA solution via Tabu Search.

    Neighbourhood move : relocate one event to a new (timeslot, room) pair.
    Tabu list          : remembers the *reversal* move (ev, old_t, old_r) so
                         the solver cannot undo a recent move unless the
                         aspiration criterion fires (new solution beats the
                         global best).
    """
    T = instance["metadata"]["num_timeslots"]
    R = instance["metadata"]["num_rooms"]

    current   = copy.deepcopy(initial_schedule)
    best      = copy.deepcopy(initial_schedule)
    cur_fit   = calculate_penalty(current, instance)
    best_fit  = cur_fit
    tabu_list: List[Tuple[int, int, int]] = []

    for _ in range(max_iterations):
        best_neighbor     = None
        best_neighbor_fit = float("inf")
        best_move         = None

        for _ in range(neighborhood_size):
            ev_id           = random.choice(list(current.keys()))
            orig_t, orig_r  = current[ev_id]
            new_t           = random.randint(0, T - 1)
            new_r           = random.randint(0, R - 1)

            if (new_t, new_r) == (orig_t, orig_r):
                continue
            if not is_feasible_move(current, instance, ev_id, new_t, new_r):
                continue

            neighbor     = copy.deepcopy(current)
            neighbor[ev_id] = (new_t, new_r)
            neighbor_fit = calculate_penalty(neighbor, instance)

            reversal  = (ev_id, orig_t, orig_r)
            is_tabu   = reversal in tabu_list
            aspiration = neighbor_fit < best_fit

            if (not is_tabu or aspiration) and neighbor_fit < best_neighbor_fit:
                best_neighbor_fit = neighbor_fit
                best_neighbor     = neighbor
                best_move         = reversal

        if best_neighbor is None:
            break  # no improving non-tabu move found

        current = best_neighbor
        cur_fit = best_neighbor_fit

        tabu_list.append(best_move)
        if len(tabu_list) > tabu_tenure:
            tabu_list.pop(0)

        if cur_fit < best_fit:
            best_fit = cur_fit
            best     = copy.deepcopy(current)

    return best


# ===========================================================================
# FULL PIPELINE
# ===========================================================================

def run_full_pipeline(
    instance: dict,
    *,
    ga_generations:    int   = 100,
    ga_pop_size:       int   = 50,
    ga_mutation_rate:  float = 0.20,
    ts_iterations:     int   = 200,
    ts_tabu_tenure:    int   = 10,
) -> Tuple[Optional[Schedule], dict]:
    """
    Execute CP → GA → Tabu Search and return
    (final_schedule, stats_dict)  or  (None, stats_dict) on failure.
    """
    stats: dict = {}

    # Phase 1
    s0 = solve_cp(instance)
    if s0 is None:
        stats["error"] = "CP solver could not find a feasible initial solution."
        return None, stats

    stats["cp_penalty"] = calculate_penalty(s0, instance)

    # Phase 2
    s_ga = run_genetic_algorithm(
        instance, s0,
        pop_size=ga_pop_size,
        generations=ga_generations,
        mutation_rate=ga_mutation_rate,
    )
    stats["ga_penalty"] = calculate_penalty(s_ga, instance)

    # Phase 3
    s_final = run_tabu_search(
        instance, s_ga,
        max_iterations=ts_iterations,
        tabu_tenure=ts_tabu_tenure,
    )
    stats["final_penalty"] = calculate_penalty(s_final, instance)

    return s_final, stats
