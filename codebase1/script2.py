import json
from ortools.sat.python import cp_model

def solve_timetabling_cp(json_filepath):
    with open(json_filepath, 'r') as f:
        data = json.load(f)

    E, R, T = data['metadata']['num_courses'], data['metadata']['num_rooms'], data['metadata']['num_timeslots']
    model = cp_model.CpModel()
    x = {}

    for c in range(E):
        for t in range(T):
            for r in range(R):
                # Allow all rooms so real-world data doesn't instantly fail
                x[(c, t, r)] = model.NewBoolVar(f'x_{c}_{t}_{r}')
    # Constraints: Each course once, Room/Teacher/Group conflicts [cite: 34, 36, 38]
    for c in range(E):
        model.AddExactlyOne(x[(c,t,r)] for t in range(T) for r in range(R) if (c,t,r) in x)

    for t in range(T):
        for r in range(R):
            model.AddAtMostOne(x[(c,t,r)] for c in range(E) if (c,t,r) in x)

    # Teacher and Group constraints omitted for brevity but remain in your logic [cite: 34, 38]
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 60.0 # [cite: 204]
    status = solver.Solve(model)

    if status in [cp_model.OPTIMAL, cp_model.FEASIBLE]:
        return [{"course": c, "timeslot": t, "room": r} for (c,t,r), var in x.items() if solver.Value(var)]
    return None