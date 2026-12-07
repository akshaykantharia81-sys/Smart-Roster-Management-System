import calendar
from datetime import date, datetime, timedelta
from collections import defaultdict
from database import get_connection
from validator import is_process_operating, validate_roster

WORK_START = "09:00"
WORK_END = "18:00"
BREAK_START = "13:00"
BREAK_END = "14:00"
BREAK_MINUTES = 60
DEFAULT_ASSIGNMENT_MINUTES = 120

def _slots():
    # Four equal 2-hour work blocks with a fixed 1-hour lunch break.
    return [("09:00","11:00"),("11:00","13:00"),("14:00","16:00"),("16:00","18:00")]

def generate_monthly_roster(year, month):
    roster, conflicts, issues = [], [], []
    with get_connection() as c:
        assignments = c.execute("""
            SELECT a.employee_id,e.employee_name,e.weekly_off_day,e.pod_id,pod.pod_name,
                   a.brand_id,b.brand_name,a.process_id,p.process_name,
                   r.operates_sunday,r.operates_public_holidays,r.operates_weekdays
            FROM assignments a
            JOIN employees e ON e.employee_id=a.employee_id
            JOIN pods pod ON pod.pod_id=e.pod_id
            JOIN brands b ON b.brand_id=a.brand_id
            JOIN processes p ON p.process_id=a.process_id
            LEFT JOIN brand_process_rules r ON r.brand_id=a.brand_id AND r.process_id=a.process_id
            WHERE e.active=1 AND b.active=1
            ORDER BY b.brand_name,p.process_name,e.employee_name
        """).fetchall()
        holidays = {r["holiday_date"]:r["holiday_name"] for r in c.execute("SELECT * FROM public_holidays")}
        avail_rows = c.execute("""SELECT employee_id,availability_date,status FROM availability
            WHERE substr(availability_date,1,7)=?""",(f"{year}-{month:02d}",)).fetchall()
        avail = {(r["employee_id"],r["availability_date"]):r["status"] for r in avail_rows}

    groups = defaultdict(list)
    for a in assignments:
        key=(a["brand_id"],a["process_id"])
        groups[key].append(dict(a))

    for day in range(1,calendar.monthrange(year,month)[1]+1):
        d=date(year,month,day); ds=d.isoformat()
        occupied=defaultdict(set)  # employee -> slots used
        day_groups=[]
        for (brand_id,process_id), team in groups.items():
            first=team[0]
            if first["operates_sunday"] is None:
                issues.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                    "issue_type":"Missing operating rule","severity":"Critical",
                    "message":"No operating-day rule is configured for this brand/process team."})
                continue
            rule={"operates_sunday":first["operates_sunday"],
                  "operates_public_holidays":first["operates_public_holidays"],
                  "operates_weekdays":first["operates_weekdays"]}
            if not is_process_operating(rule,ds,ds in holidays):
                continue

            unavailable=[]
            available_team=[]
            for member in team:
                status=avail.get((member["employee_id"],ds))
                if status is None:
                    status="Weekly Off" if d.weekday()==member["weekly_off_day"] else "Available"
                if status=="Available":
                    available_team.append(member)
                else:
                    unavailable.append((member["employee_name"],status))
            if unavailable:
                names=", ".join(f"{n} ({s})" for n,s in unavailable)
                conflicts.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                                  "employees":names,"reason":"Team member unavailable"})
                if available_team:
                    issues.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                        "issue_type":"Partial team availability","severity":"Warning",
                        "message":f"Unavailable team member(s): {names}. Available team members remain together in one shared shift."})
                else:
                    issues.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                        "issue_type":"Team availability gap","severity":"Critical",
                        "message":f"No team member is available: {names}."})
                    continue
            if available_team:
                day_groups.append(available_team)

        # Schedule larger teams first; all members of one brand/process team share the same block.
        day_groups.sort(key=lambda t:(-len(t), t[0]["brand_name"], t[0]["process_name"]))
        slots=_slots()
        for team in day_groups:
            chosen=None
            # Select a common free slot for every member; balance work toward earlier free slots.
            for idx,(start,end) in enumerate(slots):
                if all(idx not in occupied[m["employee_id"]] for m in team):
                    chosen=idx
                    break
            if chosen is None:
                first=team[0]
                names=", ".join(m["employee_name"] for m in team)
                issues.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                    "issue_type":"Schedule capacity conflict","severity":"Critical",
                    "message":f"No common non-overlapping time slot is available for the complete team: {names}. "
                              "Reduce assignments, adjust team membership, or extend working hours."})
                conflicts.append({"date":ds,"brand":first["brand_name"],"process":first["process_name"],
                                  "employees":names,"reason":"No common free time slot"})
                continue
            start,end=slots[chosen]
            for m in team:
                occupied[m["employee_id"]].add(chosen)
                roster.append({
                    "date":ds,"employee_id":m["employee_id"],"employee":m["employee_name"],
                    "pod":m["pod_name"],"brand_id":m["brand_id"],"brand":m["brand_name"],
                    "process_id":m["process_id"],"process":m["process_name"],
                    "start_time":start,"end_time":end,"break_minutes":BREAK_MINUTES,
                    "status":"Assigned"
                })

    # Independent validation: no employee can have overlapping time blocks on a date.
    issues.extend(validate_roster(year,month,roster))
    return roster, conflicts, [i for i in issues if i["issue_type"] in
        ("Team availability gap","Schedule capacity conflict")], issues
