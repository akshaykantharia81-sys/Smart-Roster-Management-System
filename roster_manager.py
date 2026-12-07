import pandas as pd
from database import get_connection

def save_roster(year,month,roster,issues):
    with get_connection() as c:
        old=c.execute("SELECT roster_id FROM roster_runs WHERE year=? AND month=? AND status='Draft'",
                      (year,month)).fetchall()
        for row in old:
            c.execute("DELETE FROM roster_runs WHERE roster_id=?",(row["roster_id"],))
        cur=c.execute("INSERT INTO roster_runs(year,month,status) VALUES(?,?,'Draft')",(year,month))
        rid=cur.lastrowid
        c.executemany("""INSERT INTO roster_entries
            (roster_id,roster_date,employee_id,brand_id,process_id,entry_status,start_time,end_time,break_minutes)
            VALUES(?,?,?,?,?,'Assigned',?,?,?)""",
            [(rid,x["date"],x["employee_id"],x["brand_id"],x["process_id"],
              x["start_time"],x["end_time"],x.get("break_minutes",60)) for x in roster])
        brand_map={r["brand_id"]:r["process_id"] for r in c.execute("SELECT brand_id,process_id FROM assignments")}
        name_to_ids={}
        for r in c.execute("""SELECT b.brand_name,b.brand_id,p.process_name,p.process_id
            FROM brands b CROSS JOIN processes p"""):
            name_to_ids[(r["brand_name"],r["process_name"])]=(r["brand_id"],r["process_id"])
        for issue in issues:
            ids=name_to_ids.get((issue.get("brand"),issue.get("process")),(None,None))
            c.execute("""INSERT INTO roster_issues
                (roster_id,issue_date,brand_id,process_id,issue_type,severity,message)
                VALUES(?,?,?,?,?,?,?)""",
                (rid,issue["date"],ids[0],ids[1],issue["issue_type"],issue["severity"],issue["message"]))
        c.execute("INSERT INTO roster_audit(roster_id,action,details) VALUES(?,?,?)",
                  (rid,"Generated",f"{len(roster)} employee assignments, {len(issues)} issues"))
        return rid

def get_saved_rosters():
    with get_connection() as c:
        return pd.read_sql_query("SELECT roster_id,year,month,status,created_at FROM roster_runs ORDER BY roster_id DESC",c)

def get_roster_entries(roster_id):
    with get_connection() as c:
        return pd.read_sql_query("""SELECT re.entry_id,re.roster_date,e.employee_name,
            b.brand_name,p.process_name,re.start_time,re.end_time,re.break_minutes,re.entry_status,
            pod.pod_name
            FROM roster_entries re LEFT JOIN employees e ON e.employee_id=re.employee_id
            LEFT JOIN pods pod ON pod.pod_id=e.pod_id
            LEFT JOIN brands b ON b.brand_id=re.brand_id
            LEFT JOIN processes p ON p.process_id=re.process_id
            WHERE re.roster_id=? ORDER BY re.roster_date,re.start_time,b.brand_name,p.process_name""",
            c,params=(roster_id,))

def get_roster_issues(roster_id):
    with get_connection() as c:
        return pd.read_sql_query("""SELECT issue_date,issue_type,severity,message
            FROM roster_issues WHERE roster_id=? ORDER BY issue_date""",c,params=(roster_id,))

def approve_roster(roster_id):
    with get_connection() as c:
        issues=c.execute("SELECT COUNT(*) n FROM roster_issues WHERE roster_id=? AND severity='Critical'",
                         (roster_id,)).fetchone()["n"]
        if issues:
            raise ValueError(f"Cannot approve: {issues} critical issue(s) remain. Resolve them and regenerate.")
        c.execute("UPDATE roster_runs SET status='Approved' WHERE roster_id=?",(roster_id,))
        c.execute("INSERT INTO roster_audit(roster_id,action,details) VALUES(?,?,?)",
                  (roster_id,"Approved","Roster approved by operations manager."))
