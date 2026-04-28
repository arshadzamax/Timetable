"""
mapper.py
---------
Transforms between MongoDB document format (used by the Node.js backend)
and the algorithm's internal instance format (used by scheduler.py).

MongoDB → Algorithm  :  build_instance()
Algorithm → MongoDB  :  map_schedule_to_output()
"""

from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Calendar — must match scheduler.py and the Node.js timetableGenerator.js
# ---------------------------------------------------------------------------
DAYS: List[str] = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]

TIME_SLOTS: List[Dict[str, str]] = [
    {"start": "09:00", "end": "10:00"},
    {"start": "10:00", "end": "11:00"},
    {"start": "11:15", "end": "12:15"},
    {"start": "14:15", "end": "15:15"},
    {"start": "15:15", "end": "16:15"},
    {"start": "16:30", "end": "17:30"},
]

SLOTS_PER_DAY: int = len(TIME_SLOTS)   # 6
NUM_DAYS:      int = len(DAYS)          # 5
TOTAL_SLOTS:   int = SLOTS_PER_DAY * NUM_DAYS  # 30

# A sensible cap so we never build an infeasible instance
MAX_SESSIONS_PER_COURSE: int = 3


# ---------------------------------------------------------------------------
# Internal type aliases
# ---------------------------------------------------------------------------
MongoDoc  = Dict[str, Any]
Schedule  = Dict[int, Tuple[int, int]]   # event_id → (timeslot, room)
Metadata  = Dict[str, Any]               # reverse-mapping metadata


# ===========================================================================
# HELPER: faculty ↔ course matching
# ===========================================================================

def _find_faculty_for_course(
    course: MongoDoc,
    faculty_list: List[MongoDoc],
) -> Optional[MongoDoc]:
    """
    Return the first faculty member whose specialization keywords appear
    in the course name / code / description.
    Falls back to None if no match is found.
    """
    course_text = " ".join(
        filter(
            None,
            [
                course.get("name", ""),
                course.get("code", ""),
                course.get("description", ""),
            ],
        )
    ).lower()

    for faculty in faculty_list:
        specs = faculty.get("specialization", [])
        if any(spec.lower() in course_text for spec in specs):
            return faculty

    return None


# ===========================================================================
# MongoDB  →  Algorithm instance
# ===========================================================================

def build_instance(
    courses_raw:  List[MongoDoc],
    faculty_raw:  List[MongoDoc],
    rooms_raw:    List[MongoDoc],
    department:   str,
    semester:     int,
) -> Tuple[Dict, Metadata]:
    """
    Filter, map, and expand MongoDB documents into the algorithm's instance.

    Expansion
    ─────────
    Each course with hoursPerWeek = H becomes H individual "events", each
    representing one 1-hour session per week.  All sessions of the same
    course share the same teacher and are constrained (in scheduler.py) to
    land on different days.

    Returns
    ───────
    (instance, metadata)

    instance  – the dict consumed by scheduler.run_full_pipeline()
    metadata  – reverse-mapping tables used by map_schedule_to_output()
    """

    # ── 1. Filter data for the requested dept + semester ──────────────────
    relevant_courses: List[MongoDoc] = [
        c for c in courses_raw
        if c.get("department", "").lower() == department.lower()
        and int(c.get("semester", -1)) == int(semester)
    ]

    # Primary pool: faculty from the same department.
    # Fallback pool: ALL faculty in the system — used when the department has
    # no registered faculty (e.g. a new/small department).
    dept_faculty: List[MongoDoc] = [
        f for f in faculty_raw
        if f.get("department", "").lower() == department.lower()
    ]
    relevant_faculty: List[MongoDoc] = dept_faculty if dept_faculty else list(faculty_raw)

    if not relevant_courses:
        empty_instance = {
            "metadata": {"num_events": 0, "num_rooms": 0, "num_timeslots": 0},
            "events": [],
            "rooms": [],
            "groups": {},
        }
        return empty_instance, {}

    if not relevant_faculty:
        raise ValueError(
            f"No faculty found in the entire system. "
            f"Please add faculty members before generating a timetable."
        )

    # ── 2. Build integer-ID lookup tables ─────────────────────────────────
    # Use the active faculty pool (dept-specific OR all faculty)
    faculty_id_to_idx: Dict[str, int] = {
        f["_id"]: idx for idx, f in enumerate(relevant_faculty)
    }
    room_id_to_idx: Dict[str, int] = {
        r["_id"]: idx for idx, r in enumerate(rooms_raw)
    }

    # algorithm index  →  MongoDB document (for reverse mapping)
    idx_to_faculty: Dict[int, MongoDoc] = {
        idx: f for idx, f in enumerate(relevant_faculty)
    }
    idx_to_room: Dict[int, MongoDoc] = {
        idx: r for idx, r in enumerate(rooms_raw)
    }
    idx_to_course: Dict[int, MongoDoc] = {
        idx: c for idx, c in enumerate(relevant_courses)
    }

    # ── 3. Assign a faculty member to each course ─────────────────────────
    # Strategy:
    #   a) Specialization match within the active faculty pool  (best)
    #   b) Round-robin from the active pool                     (fallback)
    # The active pool is already dept-specific or system-wide, so every
    # course is guaranteed to get a real faculty assignment here.
    course_to_faculty: Dict[int, MongoDoc] = {}
    for course_idx, course in enumerate(relevant_courses):
        matched = _find_faculty_for_course(course, relevant_faculty)
        if matched is None:
            # Round-robin — always produces a valid assignment
            matched = relevant_faculty[course_idx % len(relevant_faculty)]
        course_to_faculty[course_idx] = matched

    # ── 4. Expand courses into individual events ──────────────────────────
    algo_events:    List[Dict] = []
    event_id_map:   Dict[int, Dict] = {}   # event_id → {course_idx, session}
    course_event_ids: Dict[int, List[int]] = {}  # course_idx → [event_ids]

    # Student group: one group per dept+semester cohort (id = 0)
    STUDENT_GROUP: int = 0
    event_counter: int = 0

    for course_idx, course in enumerate(relevant_courses):
        hours_per_week = min(
            int(course.get("hoursPerWeek", 3)),
            MAX_SESSIONS_PER_COURSE,
        )

        faculty = course_to_faculty[course_idx]  # always a real doc now
        teacher_idx = faculty_id_to_idx[faculty["_id"]]

        course_event_ids[course_idx] = []

        for session in range(hours_per_week):
            ev = {
                "id":                  event_counter,
                "teacher_id":          teacher_idx,
                "groups":              [STUDENT_GROUP],
                "required_capacity":   30,   # default; schema has no student-count field
                "original_course_idx": course_idx,
                "session":             session,
            }
            algo_events.append(ev)
            event_id_map[event_counter] = {
                "course_idx": course_idx,
                "session":    session,
            }
            course_event_ids[course_idx].append(event_counter)
            event_counter += 1

    total_events = len(algo_events)

    # Safety: if we have more events than timeslots the instance is infeasible.
    # Trim sessions from each course until it fits.
    while total_events > TOTAL_SLOTS and any(
        len(evs) > 1 for evs in course_event_ids.values()
    ):
        # Remove the last session of the course with the most sessions
        biggest_course = max(course_event_ids, key=lambda ci: len(course_event_ids[ci]))
        removed_event = course_event_ids[biggest_course].pop()
        algo_events.remove(next(e for e in algo_events if e["id"] == removed_event))
        del event_id_map[removed_event]
        # Re-number
        event_counter = total_events - 1
        total_events -= 1

    # ── 5. Build algorithm room list ──────────────────────────────────────
    algo_rooms: List[Dict] = [
        {"id": idx, "capacity": int(r.get("capacity", 50))}
        for idx, r in enumerate(rooms_raw)
    ]

    # ── 6. Build student group dict ───────────────────────────────────────
    algo_groups: Dict[str, List[int]] = {
        str(STUDENT_GROUP): [ev["id"] for ev in algo_events]
    }

    # ── 7. Assemble instance dict ─────────────────────────────────────────
    instance: Dict = {
        "metadata": {
            "num_events":    total_events,
            "num_rooms":     len(algo_rooms),
            "num_timeslots": TOTAL_SLOTS,
        },
        "events":  algo_events,
        "rooms":   algo_rooms,
        "groups":  algo_groups,
    }

    # ── 8. Package reverse-mapping metadata ───────────────────────────────
    metadata: Metadata = {
        "idx_to_course":      idx_to_course,
        "idx_to_faculty":     idx_to_faculty,
        "idx_to_room":        idx_to_room,
        "course_to_faculty":  course_to_faculty,   # course_idx → MongoDoc | None
        "event_id_map":       event_id_map,        # event_id   → {course_idx, session}
        "course_event_ids":   course_event_ids,    # course_idx → [event_ids]
    }

    return instance, metadata


# ===========================================================================
# Algorithm schedule  →  MongoDB-compatible output
# ===========================================================================

def timeslot_to_day_time(slot_idx: int) -> Tuple[str, str, str]:
    """Convert a flat timeslot index to (day, startTime, endTime)."""
    day_idx  = slot_idx // SLOTS_PER_DAY
    time_idx = slot_idx %  SLOTS_PER_DAY
    return DAYS[day_idx], TIME_SLOTS[time_idx]["start"], TIME_SLOTS[time_idx]["end"]


def map_schedule_to_output(
    schedule: Schedule,
    metadata: Metadata,
) -> List[Dict[str, Any]]:
    """
    Convert the algorithm's internal schedule dict to a list of schedule
    entry objects ready to be stored in the Timetable.schedule array.

    Output per entry:
        courseId, facultyId, roomId   – MongoDB ObjectId strings
        day, startTime, endTime       – as used by the frontend timetable grid
        courseName, facultyName,
        roomName, timeSlot            – denormalised display values
    """
    idx_to_course   = metadata["idx_to_course"]
    idx_to_room     = metadata["idx_to_room"]
    course_to_faculty = metadata["course_to_faculty"]    # course_idx → MongoDoc
    event_id_map    = metadata["event_id_map"]           # event_id → {course_idx, …}

    entries: List[Dict[str, Any]] = []

    for event_id, (timeslot_idx, room_idx) in schedule.items():
        ev_meta    = event_id_map.get(event_id)
        if ev_meta is None:
            continue

        course_idx = ev_meta["course_idx"]
        course     = idx_to_course.get(course_idx)
        room       = idx_to_room.get(room_idx)
        faculty    = course_to_faculty.get(course_idx)

        # Skip only if the course or room IDs are completely missing
        # (should never happen, but guard against corrupted metadata)
        if not course or not room:
            continue

        day, start_time, end_time = timeslot_to_day_time(timeslot_idx)

        entries.append(
            {
                "courseId":   course["_id"],
                "facultyId":  faculty["_id"] if faculty else "unassigned",
                "roomId":     room["_id"],
                "day":        day,
                "startTime":  start_time,
                "endTime":    end_time,
                # Denormalised fields (mirrors timetableGenerator.js enrichment)
                "courseName":  course.get("name", ""),
                "facultyName": faculty.get("name", "TBD") if faculty else "TBD",
                "roomName":    room.get("name", ""),
                "timeSlot":    f"{start_time}-{end_time}",
            }
        )

    return entries
