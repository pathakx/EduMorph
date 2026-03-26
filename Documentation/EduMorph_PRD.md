# EduMorph+ Product Requirements Document (PRD)

## 1. Product Vision
To build a highly interactive, data-dense frontend experience for the **EduMorph+ Dual-Agent Ecosystem**. The interface must seamlessly toggle between a friction-free gamified study environment for Students, and a powerful, analytics-heavy control center for Educators.

## 2. Core Personas
- **The Student:** Wants visualizations of their progress (Radar charts), clear daily study paths, and fast, verified answers via Split-Screen PDF view.
- **The Educator:** Wants macro-level intelligence (Heatmaps) and automated interventions (1-Click Remedial workflows) to save time grading and analyzing.

## 3. High-Impact Frontend Implementations

### 3.1 Dual-Agent Interface & Teacher Analytics Dashboard
- **Implementation:** 
  - An animated toggle switch in the navbar to swap between "Student" and "Teacher" modes, managing global Context state.
  - **TeacherDashboard.jsx:** A dense, widget-based hub displaying aggregate class performance.
  - **Classroom Mastery Heatmap:** Built using standard CSS Grids or a library like `react-table` with conditional cell backgrounds (Green/Yellow/Red) correlating to captured quiz result averages.
  - **Syllabus Coverage Tracker:** A progress bar or donut chart comparing "Topics Uploaded" vs "Topics Queried/Tested".

### 3.2 Result Capture & Predictive Alert Workflows
- **Implementation:**
  - **Backend:** Update `POST /quiz/evaluate` to not only return scores but write the results, user ID, and *specific incorrect concepts* into a Long-Term Memory database table.
  - **AI Diagnostic Cron/Job:** A backend service that periodically aggregates these scores and flags anomalies (e.g., cluster of low scores on a specific chunk).
  - **Alert Component:** A sticky or floating notification system on the Teacher Dashboard holding these AI-flagged alerts.

### 3.3 1-Click Remedial Worksheet Generation
- **Implementation:**
  - The Alert banner features a prominent "Generate Remedial Action" button with a glowing CSS effect.
  - Clicking triggers an optimistic UI skeleton loader.
  - The backend calls the LLM with the context of the *failed concept chunks* to generate focused educational content.
  - Renders as a beautiful markdown worksheet with a "Deploy to Students" button, which pushes the document ID into the specific students' workspaces.

### 3.4 Student Gamification & Radar Analytics
- **Implementation:**
  - **Knowledge Radar:** Integrate `recharts` to render a Polygon/Radar chart on the student's Progress tab. Animate the chart mounting from `0` to the actual Long-Term Memory proficiency scores.
  - **Exam Readiness Score:** A persistent circular progress bar (e.g., 82%) that recalculates via a weighted average of their recent quiz results.
  - **AI Study Path:** A date-picker component where the student enters an exam date, triggering an LLM prompt that returns a JSON array of daily tasks mapped to a visually appealing Gantt chart or timeline component.

### 3.5 Interactive Split-Screen PDF Verification
- **Implementation:**
  - AI chat interface includes clickable citation badges (e.g., `[Doc 1, Pg 4]`).
  - Clicking triggers a CSS width transition, shrinking the chat container to 50vw and mounting a `react-pdf` viewer in the remaining space.
  - The viewer receives the page number as a prop and automatically scrolls/highlights the source.

### 3.6 3D Animated Flashcard Grid
- **Implementation:**
  - CSS Masonry layout for flashcards.
  - Standard CSS 3D transform (`perspective`, `transform-style: preserve-3d`, `rotateY(180deg)`) for the card flip interaction.
  - The back side renders rich LLM-generated JSON fields (Deep explanation, Real-life examples).
  - Incorporates a "Download" action utilizing `Blob` and URL object creation to save the markdown locally.

## 4. Technical Constraints & Data Flow
- **Framework:** React + Vite. Styling via Tailwind CSS. 
- **Charts:** `recharts` for Radar, Bar, and Line analytics.
- **Latency:** Because generating remedial analytics and insights takes heavy LLM compute (1.2s+), the frontend *must* use optimistic updates and skeleton loading screens heavily to prevent the UI from feeling frozen.
- **Database:** Supabase or an existing DB must be expanded to handle the "Long-Term Memory" relational tables: `users`, `quiz_attempts`, `concept_mastery`, and `teacher_alerts`.

---
*This PRD ensures the frontend is built to highlight the Teacher Analytics engine and Gamified Student tools, securing the platform's status as a comprehensive dual-agent ecosystem.*
