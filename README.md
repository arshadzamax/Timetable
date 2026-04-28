# 📚 Smart Classroom & Algorithmic Timetable Scheduler

![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![Frontend](https://img.shields.io/badge/Frontend-React.js%20%7C%20Tailwind-61DAFB?logo=react&logoColor=white)
![Backend](https://img.shields.io/badge/Backend-Node.js%20%7C%20Express-339933?logo=nodedotjs&logoColor=white)
![Microservice](https://img.shields.io/badge/Algorithm-Python%20%7C%20FastAPI-3776AB?logo=python&logoColor=white)
![Database](https://img.shields.io/badge/Database-MongoDB-47A248?logo=mongodb&logoColor=white)

A comprehensive **Smart Classroom Management System** that completely automates the highly complex, NP-hard problem of academic timetabling. The platform features a React/Node.js dashboard for managing resources (faculties, rooms, courses) and a dedicated **Python FastAPI microservice** that powers an advanced **three-stage algorithmic scheduling engine (CP + GA + TS)**.

This project is built upon the academic research detailed in our conference paper: *"A Hybrid CP+GA+TS Framework for Academic Timetabling."*

---

## 📸 Application Previews

<img width="1878" height="922" alt="Dashboard Overview" src="https://github.com/user-attachments/assets/6e84e2ac-f10f-4896-a203-c8b110168886" />
<img width="1888" height="902" alt="Course Management" src="https://github.com/user-attachments/assets/564d1596-83ea-49f7-ac3a-ccbe5bb9c3be" />
<img width="1897" height="910" alt="Room Configuration" src="https://github.com/user-attachments/assets/afe3955a-f8c3-4843-bcb4-d7c34f7a4165" />
<img width="1918" height="908" alt="Faculty Administration" src="https://github.com/user-attachments/assets/1e5d818d-4bcf-44af-b254-ca0fd8330e75" />
<img width="1907" height="916" alt="Timetable Generation" src="https://github.com/user-attachments/assets/be5e4200-8d7f-4d45-96b2-a14073f32989" />
<img width="1917" height="906" alt="Generated Schedule View" src="https://github.com/user-attachments/assets/2baee206-6a8f-4a5c-8051-0eba748eb138" />
<img width="1905" height="897" alt="Constraint Validations" src="https://github.com/user-attachments/assets/2f71c22a-ff22-474b-a858-22c57de01878" />

---

## 🚀 Key Features

* 🧠 **Advanced Hybrid Scheduling Engine (CP+GA+TS)**
  * **Constraint Programming (CP)**: Utilizes Google OR-Tools to guarantee absolute feasibility (zero hard-constraint violations like room or teacher overlaps).
  * **Genetic Algorithm (GA)**: Performs a global search to minimize soft-constraint penalties (e.g., student idle time, room stability).
  * **Tabu Search (TS)**: Applies aggressive localized fine-tuning to find the optimal neighborhood schedule.
* 👨‍🏫 **Faculty & Curriculum Management**
  * Manage faculty expertise, course prerequisites, credit details, and workload constraints.
* 🏫 **Smart Room Allocation**
  * Register classrooms with specific seating capacities, ensuring the algorithm only assigns rooms that meet the course demand.
* 📊 **Modern, Responsive Dashboard**
  * A beautiful, glassmorphism-inspired UI built with Tailwind CSS, offering real-time insights into active conflicts, generated schedules, and resource utilization.

---

## 🏗️ Architecture & Tech Stack

The application uses a microservices-inspired architecture:

1. **Frontend (React.js + Vite)**: A highly interactive client handling user inputs, data visualization, and schedule rendering.
2. **Backend (Node.js + Express.js)**: A robust REST API managing the MongoDB database, business logic, and orchestrating calls to the scheduling engine.
3. **Algorithm Service (Python + FastAPI)**: A dedicated computation node implementing the mathematically rigorous timetabling framework using `Google OR-Tools` and `DEAP`.

```text
smart-classroom/
├── frontend/          # React.js (Vite) Client UI
├── backend/           # Node.js + Express REST API
├── python_service/    # FastAPI CP+GA+TS Timetabling Engine
├── dataset/           # Sample JSON datasets for quick seeding
└── README.md          # Project Documentation
```

---

## ⚙️ Installation & Local Setup

### Prerequisites
* **Node.js** (v18+)
* **Python** (v3.10+)
* **MongoDB** (Local instance or MongoDB Atlas URI)

### 1. Clone the repository
```bash
git clone https://github.com/your-username/smart-classroom.git
cd smart-classroom
```

### 2. Configure Environment Variables
Create a `.env` file in the `backend/` directory:
```env
PORT=5000
MONGO_URI=mongodb://localhost:27017/timetable
```

### 3. Start the Backend API (Node.js)
```bash
cd backend
npm install
npm run dev
```
*(Optional) Seed the database with sample data: `npm run seed`*

### 4. Start the Algorithmic Engine (Python)
Open a new terminal window:
```bash
cd python_service
python -m venv venv
# Activate virtual environment (Windows: venv\Scripts\activate | Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
python -m uvicorn main:app --reload
```

### 5. Start the Frontend Application (React)
Open a new terminal window:
```bash
cd frontend
npm install
npm run dev
```

The application will be accessible at `http://localhost:5173`.

---

## 🔬 Research & Methodology

The timetabling engine inside this project is based on the research paper: **"A Hybrid CP+GA+TS Framework for Academic Timetabling"**. 

Traditional genetic algorithms often destroy constraint feasibility during crossover and mutation. To resolve this, our framework structurally isolates feasibility satisfaction from soft-constraint penalty optimization. It uses a **"Check-and-Repair" Evolutionary Navigation** system that cross-references proposed mutations against the CP baseline, ensuring generated schedules remain feasible without restricting global exploration. The architecture has been rigorously tested against synthetic datasets and the highly constrained **ITC 2007 benchmark**, successfully generating optimized schedules in under ten seconds.

**Authors:** Gautam Kumar, Arshad Zama, Bikash K Das, Ankit K Singh, Sumanth K Pandit, Khushi Kumari, Rajesh Nahak. *(Lovely Professional University, Punjab, India)*.

---

## 🤝 Contributing
Contributions are highly welcome! Whether it's optimizing the Tabu Search neighborhood moves, improving the React UI, or adding analytics, feel free to fork this repository and submit a pull request.

---

## 📜 License
This project is licensed under the **MIT License**.

---

## 💡 Acknowledgements
* The MERN Stack community
* [Google OR-Tools](https://developers.google.com/optimization) for constraint satisfaction
* [DEAP](https://deap.readthedocs.io/en/master/) for evolutionary computation
* Contributors and researchers focusing on Educational Timetabling constraints.
