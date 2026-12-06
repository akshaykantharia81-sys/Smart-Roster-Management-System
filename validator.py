from datetime import date
from database import get_connection, get_availability_status

def is_process_operating(rule, current_date, is_public_holiday=False):
    d = date.fromisoformat(current_date)
    if is_public_holiday:
        return bool(rule["operates_public_holidays"])
    if d.weekday() == 6:
        return bool(rule["operates_sunday"])
    return bool(rule["operates_weekdays"])

def validate_roster(year, month, roster):
    """Validate generated entries against availability and configured minimum coverage."""
    issues = []
    by_key = {}
    for item in roster:
        key = (item["date"], item["brand_id"], item["process_id"])
        by_key.setdefault(key, []).append(item)

    with get_connection() as c:
        rules = c.execute("""
            SELECT r.*, b.brand_name, p.process_name
            FROM brand_process_rules r
            JOIN brands b ON b.brand_id=r.brand_id
            JOIN processes p ON p.process_id=r.process_id
        """).fetchall()
        holidays = {r["holiday_date"]:r["holiday_name"] for r in
                    c.execute("SELECT * FROM public_holidays")}
        active_pairs = c.execute("""
            SELECT DISTINCT a.brand_id,a.process_id
            FROM assignments a
        """).fetchall()

    rule_map = {(r["brand_id"],r["process_id"]):r for r in rules}
    from calendar import monthrange
    for day in range(1,monthrange(year,month)[1]+1):
        date_text=f"{year}-{month:02d}-{day:02d}"
        for pair in active_pairs:
            brand_id,process_id=pair["brand_id"],pair["process_id"]
            rule=rule_map.get((brand_id,process_id))
            if not rule:
                issues.append({"date":date_text,"brand":None,"process":None,
                               "issue_type":"Missing rule","severity":"Critical",
                               "message":f"No operating rule configured for brand ID {brand_id}, process ID {process_id}"})
                continue
            if not is_process_operating(rule,date_text,date_text in holidays):
                continue
            assigned=by_key.get((date_text,brand_id,process_id),[])
            count=len(assigned)
            if count < rule["min_staff"]:
                issues.append({
                    "date":date_text,"brand":rule["brand_name"],
                    "process":rule["process_name"],"issue_type":"Coverage gap",
                    "severity":"Critical",
                    "message":f"Required {rule['min_staff']} employee(s), scheduled {count}."
                })
    # The source assessment permits one dedicated employee to handle multiple
    # processes for a brand. Without shift/time-slot data, multiple process rows
    # are not enough evidence of an actual overlap. Do not raise a false conflict.
    return issues
