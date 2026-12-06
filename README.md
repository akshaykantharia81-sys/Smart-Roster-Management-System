# Smart Roster Management System

A Streamlit + SQLite prototype for monthly employee scheduling across D2C brands, operational processes and pods.

## Features
- Central employee, pod, brand, process and assignment database.
- 30 fictional employees across 5 pods; 10 brands and 4 processes.
- Eight single-resource brands and two multi-resource brands.
- Per-brand/process operating calendars and minimum staffing rules.
- Employee-specific weekly-off days and date-specific availability.
- Public holiday calendar.
- Monthly roster generation and coverage validation.
- Company, pod, brand, process and employee roster views.
- Draft history, persistent approval and audit events.
- Manual assignment updates and availability management.

## Setup (Windows)
1. Extract the ZIP.
2. Open the extracted folder in VS Code.
3. Create/activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate
   ```
4. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
5. Initialize/migrate the database and seed sample data:
   ```powershell
   python seed_data.py
   ```
6. Start the application:
   ```powershell
   streamlit run dashboard.py
   ```

The application uses the included `roster.db` file beside `database.py`. It contains the existing starter records migrated from the uploaded project plus the 30-person fictional dataset. Keep a backup before making changes.

## Scheduling assumptions
- Operating rules belong to a brand/process pair, not globally to a brand.
- Employee weekly offs are configured per employee (weekday number: Monday=0, Sunday=6).
- A date-specific availability record overrides the default availability of Available.
- Public-holiday behavior is controlled by each brand/process rule.
- This MVP assigns every active employee-to-brand/process allocation on each operating day when available.
- It reports coverage below the configured minimum. It does not silently invent backup resources.
- A warning is raised when the same employee has multiple process assignments on the same day; in a real operation this should be resolved using shift/time-slot data or an explicit multi-process capacity model.
- Critical coverage gaps block approval; warning-level overlaps require manager review.

## Architecture
- `database.py`: SQLite schema, migrations and data access.
- `seed_data.py`: repeatable fictional sample data.
- `scheduler.py`: deterministic roster generation.
- `validator.py`: operating-day and minimum-coverage checks.
- `roster_manager.py`: roster snapshots, approval and audit trail.
- `dashboard.py`: Streamlit user interface.

## Assessment questions
1. **Data model:** Employees belong to pods; pods have leads. Assignments connect employees, brands and processes. Operating rules are attached to each brand/process pair.
2. **Scheduling:** The scheduler checks whether a brand/process operates on a date, then checks employee availability and weekly off. The validator compares scheduled staff with minimum coverage.
3. **Single vs multi-resource brands:** Single-resource brands use one employee assigned across all brand processes. Multi-resource brands distribute processes across two or three employees; one sample process has multiple resource allocations.
4. **Unavailable single-resource employee:** The employee is not scheduled and validation reports a coverage gap on required operating days.
5. **Conflicts:** Mandatory coverage gaps are Critical and prevent approval. Same-day multiple responsibilities are Warning issues for manager review.
6. **Automation vs human control:** Generation, basic validation and persistence are automated. Managers configure rules, resolve gaps, change assignments and approve rosters.
7. **Scaling:** Move to PostgreSQL, add role-based access, background scheduling jobs, explicit shift/capacity modelling, stronger constraints/optimization and automated tests.
8. **One more week:** Implement shift-level overlap/capacity constraints, alternative backup recommendations, leave approval workflow, edit impact simulation, authentication, deployment and test coverage.

## Limitations
This is a functional assessment prototype, not a production workforce optimization system. It currently uses a deterministic allocation strategy rather than a global optimization solver. Time-slot overlaps, skill eligibility, employee workload balancing, approval roles and notifications are future improvements.

## Deployment/submission
Deploy the Streamlit app (for example, Streamlit Community Cloud) with a persistent database strategy. SQLite on ephemeral hosting may lose data after redeployment; use a managed persistent database for production. Add your own GitHub URL, deployed URL and LinkedIn profile to the submission email.
