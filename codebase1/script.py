import random
import json
import os

class TimetableInstanceGenerator:
    def __init__(self, num_courses, num_rooms, num_timeslots, num_groups, seed=42):
        self.E = num_courses      # [cite: 137]
        self.R = num_rooms        # [cite: 138]
        self.T = num_timeslots    # [cite: 139]
        self.C = num_groups       # [cite: 140]
        random.seed(seed)

    def generate(self):
        # 1. Generate Rooms [cite: 146]
        rooms = [{"id": r, "capacity": random.randint(30, 100)} for r in range(self.R)]
        max_room_cap = max(r['capacity'] for r in rooms)

        # 2. Generate Curricula [cite: 141, 147]
        groups = {c: [] for c in range(self.C)}
        course_to_groups = {e: [] for e in range(self.E)}
        
        for e in range(self.E):
            assigned_groups = random.sample(range(self.C), random.randint(1, min(2, self.C)))
            for g in assigned_groups:
                groups[g].append(e)
                course_to_groups[e].append(g)

        # 3. Generate Courses with Safety Check to ensure feasibility [cite: 148, 152]
        courses = []
        for e in range(self.E):
            req_capacity = random.randint(20, max_room_cap) 
            courses.append({
                "id": e,
                "groups": course_to_groups[e],
                "required_capacity": req_capacity,
                "teacher_id": random.randint(1, int(self.E / 3) + 1)
            })

        return {
            "metadata": {"num_courses": self.E, "num_rooms": self.R, "num_timeslots": self.T, "num_groups": self.C},
            "rooms": rooms, "groups": groups, "courses": courses
        }

    def save_to_file(self, instance, filename):
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        with open(filename, 'w') as f:
            json.dump(instance, f, indent=4)

if __name__ == "__main__":
    families = {
        "small":  {"num_courses": 30,  "num_rooms": 5,  "num_timeslots": 40, "num_groups": 3},
        "medium": {"num_courses": 80,  "num_rooms": 10, "num_timeslots": 40, "num_groups": 10},
        "large":  {"num_courses": 200, "num_rooms": 20, "num_timeslots": 40, "num_groups": 20}
    }
    for name, params in families.items():
        for i in range(1, 6):
            gen = TimetableInstanceGenerator(**params, seed=42+i)
            gen.save_to_file(gen.generate(), f"data/instances/{name}_instance_{i:02d}.json")