"""
main.py  —  FastAPI service for algorithmic timetable generation
────────────────────────────────────────────────────────────────
Start with:

    cd python_service
    pip install -r requirements.txt
    uvicorn main:app --host 0.0.0.0 --port 8000 --reload

The Node.js backend calls  POST /generate  instead of the Gemini API.
"""

import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from mapper import build_instance, map_schedule_to_output
from scheduler import run_full_pipeline

# ---------------------------------------------------------------------------
app = FastAPI(
    title="Timetable Scheduler API",
    description=(
        "Generates conflict-free academic timetables using a hybrid "
        "CP → Genetic Algorithm → Tabu Search pipeline."
    ),
    version="1.0.0",
)

# Allow requests from the Node.js dev server and any future frontend origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ===========================================================================
# Pydantic request / response models
# ===========================================================================

class GenerateRequest(BaseModel):
    """
    Payload sent by the Node.js backend  (POST /generate).

    'courses', 'faculty', 'rooms'  are the raw MongoDB documents already
    fetched by the Node.js layer before calling this service.
    """

    department:   str  = Field(..., example="Computer Science")
    semester:     int  = Field(..., ge=1, le=8, example=5)
    academicYear: int  = Field(..., ge=2020, le=2040, example=2026)

    courses: List[Dict[str, Any]] = Field(..., description="MongoDB Course documents")
    faculty: List[Dict[str, Any]] = Field(..., description="MongoDB Faculty documents")
    rooms:   List[Dict[str, Any]] = Field(..., description="MongoDB Room documents")

    # Optional GA / TS tuning (sensible defaults baked in)
    ga_generations:   int   = Field(default=100, ge=10,  le=500)
    ga_pop_size:      int   = Field(default=50,  ge=10,  le=200)
    ga_mutation_rate: float = Field(default=0.20, ge=0.05, le=0.60)
    ts_iterations:    int   = Field(default=200, ge=20,  le=1000)
    ts_tabu_tenure:   int   = Field(default=10,  ge=5,   le=50)


class ScheduleEntry(BaseModel):
    courseId:    str
    facultyId:   str
    roomId:      str
    day:         str
    startTime:   str
    endTime:     str
    courseName:  str
    facultyName: str
    roomName:    str
    timeSlot:    str


class AlgorithmStats(BaseModel):
    cp_penalty:     Optional[int]   = None
    ga_penalty:     Optional[int]   = None
    final_penalty:  Optional[int]   = None
    runtime_seconds: float          = 0.0
    algorithm:      str             = "CP + Genetic Algorithm + Tabu Search"
    total_events:   int             = 0


class GenerateResponse(BaseModel):
    success:  bool
    schedule: List[Dict[str, Any]]
    stats:    AlgorithmStats
    error:    Optional[str] = None


# ===========================================================================
# Routes
# ===========================================================================

@app.get("/health", summary="Health check")
async def health_check():
    """Simple liveness probe — the Node.js backend polls this on startup."""
    return {"status": "ok", "service": "Timetable Algorithm API", "version": "1.0.0"}


@app.post(
    "/generate",
    response_model=GenerateResponse,
    summary="Generate a timetable",
    description=(
        "Runs the three-phase algorithm (CP → GA → Tabu Search) on the "
        "provided department/semester data and returns a conflict-free "
        "weekly schedule compatible with the Timetable MongoDB schema."
    ),
)
async def generate_timetable(req: GenerateRequest):
    t_start = time.perf_counter()

    # ── Step 1: Build the algorithm instance ─────────────────────────────
    try:
        instance, metadata = build_instance(
            courses_raw=req.courses,
            faculty_raw=req.faculty,
            rooms_raw=req.rooms,
            department=req.department,
            semester=req.semester,
        )
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Instance building failed: {exc}")

    num_events = instance["metadata"].get("num_events", 0)

    if num_events == 0:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No courses found for department='{req.department}', "
                f"semester={req.semester}. Seed the database first."
            ),
        )

    num_rooms = instance["metadata"].get("num_rooms", 0)
    if num_rooms == 0:
        raise HTTPException(status_code=404, detail="No rooms found in the database.")

    # ── Step 2: Run the full pipeline ─────────────────────────────────────
    try:
        final_schedule, algo_stats = run_full_pipeline(
            instance,
            ga_generations=req.ga_generations,
            ga_pop_size=req.ga_pop_size,
            ga_mutation_rate=req.ga_mutation_rate,
            ts_iterations=req.ts_iterations,
            ts_tabu_tenure=req.ts_tabu_tenure,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Algorithm execution failed: {exc}"
        )

    if final_schedule is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "CP solver could not find a feasible initial solution. "
                "Possible causes: too many courses for available timeslots, "
                "or no rooms with sufficient capacity."
            ),
        )

    # ── Step 3: Map output back to MongoDB-compatible format ──────────────
    try:
        schedule_entries = map_schedule_to_output(final_schedule, metadata)
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Output mapping failed: {exc}"
        )

    runtime = round(time.perf_counter() - t_start, 2)

    stats = AlgorithmStats(
        cp_penalty=algo_stats.get("cp_penalty"),
        ga_penalty=algo_stats.get("ga_penalty"),
        final_penalty=algo_stats.get("final_penalty"),
        runtime_seconds=runtime,
        total_events=len(schedule_entries),
    )

    return GenerateResponse(
        success=True,
        schedule=schedule_entries,
        stats=stats,
    )


# ---------------------------------------------------------------------------
# Development entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
