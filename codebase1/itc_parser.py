import urllib.request
import json
import os

def download_itc_instance(filename="comp01.ctt"):
    # Reliable GitHub mirror for the ITC 2007 Curriculum-Based Timetabling datasets
    url = f"https://raw.githubusercontent.com/Docheinstein/itc2007-cct/master/datasets/{filename}"
    os.makedirs("data/itc_raw", exist_ok=True)
    filepath = f"data/itc_raw/{filename}"
    
    if not os.path.exists(filepath):
        print(f"Downloading {filename} from ITC 2007 benchmark repository...")
        urllib.request.urlretrieve(url, filepath)
        print("Download complete!")
    else:
        print(f"File {filename} already exists.")
    return filepath

def convert_ctt_to_json(ctt_filepath, json_filepath):
    print("Parsing ITC 2007 format into your JSON structure...")
    with open(ctt_filepath, 'r') as f:
        lines = [line.strip() for line in f.readlines() if line.strip()]

    metadata = {}
    rooms = []
    courses_temp = {}
    groups_temp = {}
    
    # 1. Parse Metadata
    days = int([l for l in lines if l.startswith("Days:")][0].split()[1])
    periods = int([l for l in lines if l.startswith("Periods_per_day:")][0].split()[1])
    metadata["num_timeslots"] = days * periods
    
    # 2. Parse Rooms
    room_idx = lines.index("ROOMS:") + 1
    r_id = 0
    while room_idx < len(lines) and not lines[room_idx].endswith(":"):
        parts = lines[room_idx].split()
        rooms.append({"id": r_id, "capacity": int(parts[1]), "name": parts[0]})
        r_id += 1
        room_idx += 1
    metadata["num_rooms"] = len(rooms)

    # 3. Parse Courses (ITC courses often have multiple lectures. We split them into individual events)
    course_idx = lines.index("COURSES:") + 1
    teacher_map = {}
    c_id_counter = 0
    
    while course_idx < len(lines) and not lines[course_idx].endswith(":"):
        parts = lines[course_idx].split()
        c_name, t_name, num_lectures, _, students = parts[0], parts[1], int(parts[2]), parts[3], int(parts[4])
        
        if t_name not in teacher_map:
            teacher_map[t_name] = len(teacher_map)
            
        for _ in range(num_lectures):
            courses_temp[c_id_counter] = {
                "id": c_id_counter,
                "name": c_name,
                "groups": [], # Will fill this next
                "required_capacity": students,
                "teacher_id": teacher_map[t_name]
            }
            c_id_counter += 1
        course_idx += 1
        
    metadata["num_courses"] = len(courses_temp)

    # 4. Parse Curricula (Student Groups)
    curr_idx = lines.index("CURRICULA:") + 1
    g_id = 0
    while curr_idx < len(lines) and not lines[curr_idx].endswith(":"):
        parts = lines[curr_idx].split()
        course_names_in_group = parts[2:]
        
        groups_temp[g_id] = []
        for c_id, c_data in courses_temp.items():
            if c_data["name"] in course_names_in_group:
                groups_temp[g_id].append(c_id)
                courses_temp[c_id]["groups"].append(g_id)
                
        g_id += 1
        curr_idx += 1
        
    metadata["num_groups"] = len(groups_temp)

    # Compile Final JSON
    final_json = {
        "metadata": metadata,
        "rooms": rooms,
        "groups": groups_temp,
        "courses": list(courses_temp.values())
    }

    os.makedirs(os.path.dirname(json_filepath), exist_ok=True)
    with open(json_filepath, 'w') as f:
        json.dump(final_json, f, indent=4)
    print(f"Successfully generated {json_filepath}!")

if __name__ == "__main__":
    # Download the standard comp01 benchmark
    raw_file = download_itc_instance("comp01.ctt")
    
    # Save it directly into your instances folder with a special prefix
    # so your runner will automatically pick it up!
    convert_ctt_to_json(raw_file, "data/instances/ITC2007_comp01.json")