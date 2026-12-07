# Smart Roster Management System — Time-Slot Edition

A Streamlit + SQLite roster planner with team-based scheduling across multiple D2C brands and processes.

## Working hours and shift design
- Daily window: **09:00–18:00**
- Lunch break: **13:00–14:00 (60 minutes)**
- Four two-hour blocks: 09:00–11:00, 11:00–13:00, 14:00–16:00, 16:00–18:00.
- All employees assigned to the same brand/process team receive the same block.
- An employee can be assigned to multiple brands/processes on one day if the blocks do not overlap.
- The scheduler does not impose a fixed minimum headcount per brand/process. The legacy `min_staff` database column is retained for compatibility but ignored.

## Scheduling behavior
1. The app groups assignment rows into brand/process teams.
2. It checks each team member's weekly off, leave, holiday and comp-off status.
3. Available team members are kept together in one shared block. Unavailable members are skipped and reported as a warning; if the entire team is unavailable, a critical coverage issue is recorded.
4. It allocates one common time block to every member of a team.
5. A member cannot occupy the same time block for two different assignments.
6. If no common slot is available, the scheduler reports a capacity conflict rather than silently double-booking the employee.

The allocation is deterministic and greedy (larger teams are placed first). It is an assessment prototype, not a mathematical optimization solver. If employees have more than four two-hour assignments in a day, or team combinations compete for the same slots, a capacity issue can remain.

## Setup on Windows
```powershell
python -m venv venv
.\venv\Scripts\Activate
python -m pip install -r requirements.txt
streamlit run dashboard.py
```

The included `roster.db` is a copy of the database supplied for this update. The app automatically adds the `start_time`, `end_time` and `break_minutes` columns to roster entries. Keep the original database backup before experimenting.

## GitHub / Streamlit Cloud
Commit and push the updated files to the connected branch. Streamlit Community Cloud will redeploy when that branch changes. Do not commit your virtual environment. SQLite storage on ephemeral hosting may not be durable across app restarts/redeployments; use managed persistent storage for a real deployment.

## Manager operating guide

The dashboard Overview page displays the rules, workflow, pre-approval checklist and current limitations for managers. Review it before creating a roster.

### Manager checklist
1. Verify employees, pods and team membership.
2. Assign each employee only to processes/brands they are trained to support.
3. Enter weekly offs, leave, holidays and comp-offs.
4. Configure operating days for each brand/process.
5. Generate the roster and inspect Company, Pod, Brand, Process and Employee views.
6. Review warnings and critical capacity issues. Update inputs and regenerate a draft if needed.
7. Approve only after reviewing the complete roster.

### Important limitations
- Four fixed two-hour work blocks; no custom shift lengths or custom lunch timing.
- Deterministic greedy scheduling, not a global optimization solver.
- No skill validation, workload-volume balancing, SLA forecasting or automatic backup discovery.
- Available team members stay together; unavailable members are omitted and reported as warnings. If all team members are unavailable, the team gets a critical issue.
- A scheduled two-hour block does not by itself guarantee full-day service coverage or SLA compliance.
- Existing saved rosters are snapshots. Generate a new draft after changing team membership, availability or operating days.
- Local SQLite is suitable for the assessment prototype; production deployment needs managed persistent storage and access controls.
