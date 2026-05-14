import express from "express";
import { GoogleGenAI } from "@google/genai";
import dotenv from "dotenv";
import Timetable from "../models/Timetable.js";
import Course from "../models/Course.js";
import Faculty from "../models/Faculty.js";
import Room from "../models/Room.js";

dotenv.config();

const router = express.Router();

const ai = new GoogleGenAI({
  apiKey: process.env.GOOGLE_API_KEY,
});

router.post("/", async (req, res) => {
  try {
    const { message, history, context } = req.body;

    if (!message) {
      return res.status(400).json({ error: "Message is required" });
    }

    // Fetch mapping data to convert ObjectIDs to names
    const courses = await Course.find({}, '_id name code');
    const faculties = await Faculty.find({}, '_id name');
    const rooms = await Room.find({}, '_id name');

    const courseMap = {};
    courses.forEach(c => courseMap[c._id.toString()] = `${c.name} (${c.code})`);
    const facultyMap = {};
    faculties.forEach(f => facultyMap[f._id.toString()] = f.name);
    const roomMap = {};
    rooms.forEach(r => roomMap[r._id.toString()] = r.name);

    // Fetch all available timetables with their full schedule details
    const allTimetables = await Timetable.find({}, 'name department semester year schedule conflicts');
    let availableTimetablesList = "";
    
    if (allTimetables.length > 0) {
      allTimetables.forEach(t => {
        availableTimetablesList += `\n--- Timetable: ${t.name} (Dept: ${t.department}, Sem: ${t.semester}, Year: ${t.year}) ---\n`;
        if (t.schedule && t.schedule.length > 0) {
          t.schedule.forEach(entry => {
            const courseName = courseMap[entry.courseId] || entry.courseId;
            const roomName = roomMap[entry.roomId] || entry.roomId;
            const facultyName = facultyMap[entry.facultyId] || entry.facultyId;
            availableTimetablesList += `- ${entry.day} ${entry.startTime}-${entry.endTime}: Course ${courseName} in Room ${roomName} with Faculty ${facultyName} (${entry.type})\n`;
          });
        } else {
          availableTimetablesList += "No schedule entries available.\n";
        }
        
        if (t.conflicts && t.conflicts.length > 0) {
          availableTimetablesList += `Conflicts:\n`;
          t.conflicts.forEach(c => {
            availableTimetablesList += `- ${c.type}: ${c.message}\n`;
          });
        }
      });
    } else {
      availableTimetablesList = "No timetables currently generated in the database.";
    }

    // Prepare context system instruction
    let systemInstruction = "You are an intelligent AI assistant helping a user manage and understand their academic timetables.\n\n";
    systemInstruction += "Here is the comprehensive list of ALL timetables and their FULL schedules currently stored in the system:\n" + availableTimetablesList + "\n\n";
    
    if (context) {
      systemInstruction += `Note: The user is CURRENTLY VIEWING this specific timetable in their UI: ${context.name}. Prioritize discussing this one if the user uses pronouns like 'this' or 'my' timetable.\n`;
    }
    systemInstruction += "\nAnswer the user's questions concisely and directly based on the timetable context provided. You have access to all schedules, so if a user asks about any timetable, answer them directly. If the user asks something outside the context of academic scheduling or timetables, politely guide them back.";

    // Convert history to Gemini format if needed, but since we are using generateContent directly, 
    // we can use a simpler approach: passing history as context string or using a chat session.
    // For simplicity, let's prepend history to the prompt if any, or construct contents array.
    
    const contents = [];
    if (history && history.length > 0) {
      history.forEach(msg => {
        contents.push({
          role: msg.role === 'user' ? 'user' : 'model',
          parts: [{ text: msg.text }]
        });
      });
    }
    
    contents.push({
      role: 'user',
      parts: [{ text: message }]
    });

    const response = await ai.models.generateContent({
      model: "gemini-3-flash-preview",
      contents: contents,
      config: {
        systemInstruction: systemInstruction,
        temperature: 0.5,
      }
    });

    res.json({ reply: response.text });
  } catch (error) {
    console.error("Error in chat route:", error);
    res.status(500).json({ error: "Failed to generate AI response" });
  }
});

export const chatRouter = router;
