import calendar
from datetime import date
from database import get_connection, get_availability_status
from validator import is_process_operating, validate_roster

def generate_monthly_roster(year, month):
    roster=[]
    conflicts=[]
    with get_connection() as c:
        assignments=c.execute("""
            SELECT a.employee_id,e.employee_name,e.weekly_off_day,
                   a.brand_id,b.brand_name,a.process_id,p.process_name,
                   r.operates_sunday,r.operates_public_holidays,r.operates_weekdays,r.min_staff
            FROM assignments a
            JOIN employees e ON e.employee_id=a.employee_id
            JOIN brands b ON b.brand_id=a.brand_id
            JOIN processes p ON p.process_id=a.process_id
            LEFT JOIN brand_process_rules r
              ON r.brand_id=a.brand_id AND r.process_id=a.process_id
            WHERE e.active=1 AND b.active=1
            ORDER BY b.brand_name,p.process_name,e.employee_name
        """).fetchall()
        holidays={r["holiday_date"]:r["holiday_name"] for r in
                  c.execute("SELECT * FROM public_holidays")}
        availability_rows=c.execute("""
            SELECT employee_id,availability_date,status
            FROM availability
            WHERE substr(availability_date,1,7)=?
        """,(f"{year}-{month:02d}",)).fetchall()
        availability_map={(r["employee_id"],r["availability_date"]):r["status"]
                          for r in availability_rows}
    days=calendar.monthrange(year,month)[1]
    for day in range(1,days+1):
        d=date(year,month,day)
        ds=d.isoformat()
        for a in assignments:
            if a["operates_sunday"] is None:
                conflicts.append({"date":ds,"employee":a["employee_name"],
                    "brand":a["brand_name"],"process":a["process_name"],
                    "reason":"Missing operating rule"})
                continue
            rule={"operates_sunday":a["operates_sunday"],
                  "operates_public_holidays":a["operates_public_holidays"],
                  "operates_weekdays":a["operates_weekdays"]}
            if not is_process_operating(rule,ds,ds in holidays):
                continue
            # An explicit date-specific status overrides the employee's default weekly off.
            status=availability_map.get((a["employee_id"],ds))
            if status is None:
                status = "Weekly Off" if d.weekday()==a["weekly_off_day"] else "Available"
            if status=="Available":
                roster.append({
                    "date":ds,"employee_id":a["employee_id"],
                    "employee":a["employee_name"],"brand_id":a["brand_id"],
                    "brand":a["brand_name"],"process_id":a["process_id"],
                    "process":a["process_name"],"status":"Assigned"
                })
            else:
                conflicts.append({"date":ds,"employee":a["employee_name"],
                    "brand":a["brand_name"],"process":a["process_name"],
                    "reason":status})
    issues=validate_roster(year,month,roster)
    coverage_gaps=[i for i in issues if i["issue_type"]=="Coverage gap"]
    # Also expose availability conflicts separately; don't incorrectly label every leave
    # as a coverage gap if another employee maintains the required minimum.
    return roster, conflicts, coverage_gaps, issues
