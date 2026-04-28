// backend/utils/timetableGenerator.js
//
// Timetable generation is now powered by the Python algorithm service
// (CP → Genetic Algorithm → Tabu Search) running on PYTHON_SERVICE_URL.
//
// If the Python service is unreachable or returns an error, the code
// automatically falls back to the local deterministic greedy algorithm
// so the app never leaves the user with a broken Generate button.

import Course       from '../models/course.js';
import Faculty      from '../models/Faculty.js';
import Room         from '../models/Room.js';
import Timetable    from '../models/Timetable.js';
import Notification from '../models/Notification.js';
import dotenv       from 'dotenv';

dotenv.config({ quiet: true });

// ---------------------------------------------------------------------------
// Config
// ---------------------------------------------------------------------------
const PYTHON_SERVICE_URL = process.env.PYTHON_SERVICE_URL || 'http://localhost:8000';

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const TIME_SLOTS = [
  { start: '09:00', end: '10:00' },
  { start: '10:00', end: '11:00' },
  { start: '11:15', end: '12:15' },
  { start: '14:15', end: '15:15' },
  { start: '15:15', end: '16:15' },
  { start: '16:30', end: '17:30' },
];
const WEEKS = 13;


// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Weekly sessions for a course (used only by the fallback greedy). */
function getWeeklySessions(course) {
  if (course.totalHours && Number(course.totalHours) > 0) {
    return Math.ceil(Number(course.totalHours) / WEEKS);
  }
  return Number(course.hoursPerWeek) || 3;
}

/** Faculty-course matching by specialization (fallback greedy + mapper). */
function findFacultyForCourse(course, facultyList) {
  const courseText = [course.name, course.code, course.description]
    .filter(Boolean).join(' ').toLowerCase();
  return facultyList.find(f =>
    (f.specialization || []).some(spec => courseText.includes(spec.toLowerCase()))
  );
}

/**
 * Convert Mongoose documents to plain JSON objects safe for JSON.stringify.
 * Mongoose ObjectIds serialise to their hex string via .toJSON().
 */
function docsToPlain(docs) {
  return JSON.parse(JSON.stringify(docs));
}


// ---------------------------------------------------------------------------
// Fallback: local deterministic greedy
// ---------------------------------------------------------------------------

function generateDeterministicSchedule(relevantCourses, relevantFaculty, allRooms) {
  const schedule      = [];
  const bookedFaculty = new Set();
  const bookedRooms   = new Set();

  for (const course of relevantCourses) {
    const faculty = findFacultyForCourse(course, relevantFaculty);
    if (!faculty) {
      console.warn(`[Greedy] No matching faculty for "${course.name}" — skipping.`);
      continue;
    }

    const sessions = getWeeklySessions(course);
    for (let s = 0; s < sessions; s++) {
      let assigned = false;

      outer: for (const day of DAYS) {
        for (const slot of TIME_SLOTS) {
          const slotKey = `${day}-${slot.start}-${slot.end}`;
          if (bookedFaculty.has(`${faculty._id}_${slotKey}`)) continue;

          const room = allRooms.find(r => !bookedRooms.has(`${r._id}_${slotKey}`));
          if (!room) continue;

          bookedFaculty.add(`${faculty._id}_${slotKey}`);
          bookedRooms.add(`${room._id}_${slotKey}`);

          schedule.push({
            courseId:  String(course._id),
            facultyId: String(faculty._id),
            roomId:    String(room._id),
            day,
            startTime: slot.start,
            endTime:   slot.end,
          });

          assigned = true;
          break outer;
        }
      }

      if (!assigned) {
        console.warn(`[Greedy] Could not schedule session ${s + 1} for "${course.name}".`);
      }
    }
  }

  return schedule;
}


// ---------------------------------------------------------------------------
// Save to MongoDB (shared by both paths)
// ---------------------------------------------------------------------------

async function createAndSaveTimetable(schedule, request, allCourses, allFaculty, allRooms, source) {
  if (!Array.isArray(schedule) || schedule.length === 0) {
    throw new Error('The schedule array is empty — nothing to save.');
  }

  // Enrich each entry with human-readable names (Python service may already
  // include them; the spread ensures we don't overwrite good values).
  const enrichedSchedule = schedule.map(entry => {
    const course  = allCourses.find(c => String(c._id) === entry.courseId);
    const faculty = allFaculty.find(f => String(f._id) === entry.facultyId);
    const room    = allRooms.find(r  => String(r._id)  === entry.roomId);
    return {
      ...entry,
      courseName:  entry.courseName  || (course  ? course.name  : 'Unknown'),
      facultyName: entry.facultyName || (faculty ? faculty.name : 'Unknown'),
      roomName:    entry.roomName    || (room    ? room.name    : 'Unknown'),
      timeSlot:    entry.timeSlot    || `${entry.startTime}-${entry.endTime}`,
    };
  });

  const totalHours     = enrichedSchedule.length;
  const availableSlots = DAYS.length * TIME_SLOTS.length;
  const utilizationRate = Math.round((totalHours / availableSlots) * 100);

  const timetableData = {
    name:       `${request.department} - Semester ${request.semester} ${request.academicYear}`,
    department: request.department,
    semester:   String(request.semester),
    year:       parseInt(request.academicYear, 10),
    schedule:   enrichedSchedule,
    conflicts:  [],
    status:     'draft',
    metadata:   { totalHours, utilizationRate, conflictCount: 0 },
  };

  const timetable = new Timetable(timetableData);
  const created   = await timetable.save();

  // Notification labels per source
  const labels = {
    algorithm: { title: 'Timetable Generated',          type: 'success' },
    fallback:  { title: 'Fallback Timetable Generated', type: 'warning' },
  };
  const label = labels[source] ?? labels.algorithm;

  await new Notification({
    title:   label.title,
    message: source === 'fallback'
      ? `Python service unavailable. Used greedy fallback for "${created.name}" — ${totalHours} entries.`
      : `Algorithm (CP + GA + Tabu Search) generated "${created.name}" — ${totalHours} entries.`,
    type: label.type,
  }).save();

  return created;
}


// ---------------------------------------------------------------------------
// Python service call
// ---------------------------------------------------------------------------

async function callPythonService(payload) {
  const controller    = new AbortController();
  // 5-minute timeout — the CP + GA + TS pipeline can take a while
  const timeoutHandle = setTimeout(() => controller.abort(), 5 * 60 * 1000);

  try {
    const response = await fetch(`${PYTHON_SERVICE_URL}/generate`, {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify(payload),
      signal:  controller.signal,
    });

    if (!response.ok) {
      const body = await response.json().catch(() => ({}));
      throw new Error(body.detail || `Python service returned HTTP ${response.status}`);
    }

    const result = await response.json();

    if (!Array.isArray(result.schedule) || result.schedule.length === 0) {
      throw new Error('Python service returned an empty or invalid schedule.');
    }

    console.log(
      `[Python] Schedule ready — ${result.schedule.length} entries | ` +
      `CP: ${result.stats?.cp_penalty} → GA: ${result.stats?.ga_penalty} → ` +
      `Final: ${result.stats?.final_penalty} | Runtime: ${result.stats?.runtime_seconds}s`
    );

    return result.schedule;

  } finally {
    clearTimeout(timeoutHandle);
  }
}


// ---------------------------------------------------------------------------
// Public API  (same signature as before — routes don't change)
// ---------------------------------------------------------------------------

/**
 * generateTimetableWithAI(request)
 *
 * Despite the legacy name, this function now calls the Python algorithm
 * service (CP → GA → Tabu Search) instead of an LLM.
 *
 * @param {object} request  { department, semester, academicYear }
 * @returns Saved Timetable document
 */
export async function generateTimetableWithAI(request) {
  console.log('=== STARTING ALGORITHM TIMETABLE GENERATION ===');
  console.log('Request:', request);

  const { department, semester, academicYear } = request;

  if (!department || !semester || !academicYear) {
    throw new Error('department, semester, and academicYear are all required.');
  }

  try {
    // ── 1. Fetch data from MongoDB ───────────────────────────────────────
    console.log('[DB] Fetching courses, faculty, rooms...');
    const [allCourses, allFaculty, allRooms] = await Promise.all([
      Course.find({}),
      Faculty.find({}),
      Room.find({}),
    ]);

    const relevantCourses = allCourses.filter(c =>
      (c.department || '').toLowerCase() === department.toLowerCase() &&
      Number(c.semester)                 === Number(semester)
    );

    if (relevantCourses.length === 0) {
      throw new Error(
        `No courses found for ${department}, Semester ${semester}. ` +
        `Run the seed script or add courses first.`
      );
    }

    const deptFaculty = allFaculty.filter(f =>
      (f.department || '').toLowerCase() === department.toLowerCase()
    );
    
    // If the department has no faculty, allow ANY faculty across the system to be matched
    const relevantFaculty = deptFaculty.length > 0 ? deptFaculty : allFaculty;

    console.log(
      `[DB] Found ${relevantCourses.length} courses, ` +
      `${relevantFaculty.length} faculty pool size, ${allRooms.length} rooms`
    );

    // ── 2. Try the Python algorithm service ──────────────────────────────
    let schedule;
    let source;

    try {
      console.log(`[Python] Calling ${PYTHON_SERVICE_URL}/generate ...`);

      schedule = await callPythonService({
        department,
        semester:     Number(semester),
        academicYear: Number(academicYear),
        // Send ALL docs — the Python mapper does its own dept+semester filter
        courses: docsToPlain(allCourses),
        faculty: docsToPlain(allFaculty),
        rooms:   docsToPlain(allRooms),
      });

      source = 'algorithm';

    } catch (pyError) {
      // ── 3. Graceful fallback to local greedy ────────────────────────────
      console.warn(`[Python] Service call failed: ${pyError.message}`);
      console.warn('[Fallback] Switching to deterministic greedy algorithm...');

      schedule = generateDeterministicSchedule(relevantCourses, relevantFaculty, allRooms);
      source   = 'fallback';

      if (!schedule || schedule.length === 0) {
        throw new Error(
          'Both the Python algorithm service and the local fallback failed to produce a schedule. ' +
          `Python error: ${pyError.message}`
        );
      }

      console.log(`[Fallback] Greedy produced ${schedule.length} entries.`);
    }

    // ── 4. Persist and return ────────────────────────────────────────────
    return await createAndSaveTimetable(schedule, request, allCourses, allFaculty, allRooms, source);

  } catch (err) {
    console.error('[Generator] Fatal error:', err.message);

    await new Notification({
      title:   'Timetable Generation Failed',
      message: err.message || 'An unknown error occurred.',
      type:    'error',
    }).save();

    throw err;
  }
}