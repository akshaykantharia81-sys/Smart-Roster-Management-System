from datetime import date
from calendar import monthrange
from collections import defaultdict
from database import get_connection

def is_process_operating(rule,current_date,is_public_holiday=False):
    d=date.fromisoformat(current_date)
    if is_public_holiday:
        return bool(rule["operates_public_holidays"])
    if d.weekday()==6:
        return bool(rule["operates_sunday"])
    return bool(rule["operates_weekdays"])

def validate_roster(year,month,roster):
    """Validate time overlaps and assignment timing; no artificial per-brand headcount floor."""
    issues=[]
    by_employee_day=defaultdict(list)
    for item in roster:
        by_employee_day[(item["employee_id"],item["date"])].append(item)

    for (employee_id,day), entries in by_employee_day.items():
        entries=sorted(entries,key=lambda x:x["start_time"])
        for prev,current in zip(entries,entries[1:]):
            if current["start_time"] < prev["end_time"]:
                issues.append({"date":day,"brand":current["brand"],"process":current["process"],
                    "issue_type":"Shift overlap","severity":"Critical",
                    "message":f"{current['employee']} has overlapping assignments: "
                              f"{prev['brand']} / {prev['process']} ({prev['start_time']}-{prev['end_time']}) and "
                              f"{current['brand']} / {current['process']} ({current['start_time']}-{current['end_time']})."})
    # Every member of a team must have the exact same time block.
    teams=defaultdict(list)
    for item in roster:
        teams[(item["date"],item["brand_id"],item["process_id"])].append(item)
    for (day,brand_id,process_id), members in teams.items():
        times={(m["start_time"],m["end_time"]) for m in members}
        if len(times)>1:
            issues.append({"date":day,"brand":members[0]["brand"],"process":members[0]["process"],
                "issue_type":"Team timing mismatch","severity":"Critical",
                "message":"Members of the same brand/process team must work the same time slot."})
    return issues
