# GradeTracker Test Plan and Record

Run these tests on the deployed local Docker prototype and fill in the Actual Result and Status columns during your own demonstration. Do not claim tests passed until you have performed them.

| ID | Test | Expected result | Actual result | Status |
|---|---|---|---|---|
| T01 | Login with valid student credentials | Student dashboard opens | To be completed | Pending |
| T02 | Login with incorrect password | Error message; session not created | To be completed | Pending |
| T03 | Student opens instructor course URL | Access denied (403) | To be completed | Pending |
| T04 | Instructor creates an assessment | Assessment and missing score rows are created; students notified | To be completed | Pending |
| T05 | Instructor records valid score | Score saved and student notified | To be completed | Pending |
| T06 | Instructor records score above maximum | Validation error; score not saved | To be completed | Pending |
| T07 | Student views dashboard | Scores and missing requirements appear | To be completed | Pending |
| T08 | Instructor opens reports | Course record counts appear | To be completed | Pending |
| T09 | Administrator opens audit log | Recent actions appear | To be completed | Pending |
| T10 | User logs out | Session ends and login page appears | To be completed | Pending |

## Known prototype limitations
- Demo dataset contains one course, one instructor, and one student.
- Account creation, password reset, CSV export, email/SMS delivery, and production deployment configuration are not included.
- Notifications are in-app only.
- Grade average is a simple display metric and does not implement the institution's official grading formula.
