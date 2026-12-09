# GradeTracker – IS104 Final Project Prototype

## Features
- Login with student, instructor, and administrator roles
- Instructor assessment creation and score recording
- Student view of scores and missing requirements
- Notifications when assessments or scores are updated
- Dashboard, course reports, and administrator audit log
- SQLite database and Docker deployment

## Run with Docker
1. Install Docker Desktop.
2. In this folder, create a `.env` file and set a strong `SECRET_KEY`.
3. Run `docker compose up --build`.
4. Open http://localhost:5000.

The database is stored in a Docker named volume. Demo data is seeded on first start.

## Demo accounts
- Student: `student` / `Student123!`
- Instructor: `teacher` / `Teacher123!`
- Administrator: `admin` / `Admin123!`

Change these passwords and the Flask secret key before any public deployment. These accounts are for classroom demonstration only.

## Important scope notes
This is a classroom prototype, not connected to the official DEBESMSCAT portal. The student dashboard computes a simple average of recorded assessment percentages for demonstration; it is not an official weighted grade or registrar-approved final grade. No real student records should be entered.

## Suggested Git workflow
`git init`, then commit in small milestones: database/authentication, grade workflow, notifications/reports, testing and documentation.
