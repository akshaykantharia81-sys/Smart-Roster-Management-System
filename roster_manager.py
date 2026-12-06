import pandas as pd
from database import get_connection

def save_roster(year,month,roster,issues):
    with get_connection() as c:
        # A new draft replaces only another Draft for the same month; approved history remains.
        old=c.execute("""
            SELECT roster_id FROM roster_runs
            WHERE year=? AND month=? AND status='Draft'
        """,(year,month)).fetchall()
        for row in old:
            c.execute("DELETE FROM roster_runs WHERE roster_id=?",(row["roster_id"],))
        cur=c.execute("INSERT INTO roster_runs(year,month,status) VALUES(?,?,'Draft')",(year,month))
        rid=cur.lastrowid
        c.executemany("""
            INSERT INTO roster_entries(roster_id,roster_date,employee_id,brand_id,process_id,entry_status)
            VALUES(?,?,?,?,?,'Assigned')
        """,[(rid,x["date"],x["employee_id"],x["brand_id"],x["process_id"]) for x in roster])
        c.executemany("""
            INSERT INTO roster_issues(roster_id,issue_date,brand_id,process_id,issue_type,severity,message)
            VALUES(?,?,?,?,?,?,?)
        """,[(rid,x["date"],None,None,x["issue_type"],x["severity"],x["message"]) for x in issues])
        c.execute("INSERT INTO roster_audit(roster_id,action,details) VALUES(?,?,?)",
                  (rid,"Generated",f"{len(roster)} assignments, {len(issues)} issues"))
        return rid

def get_saved_rosters():
    with get_connection() as c:
        return pd.read_sql_query("""
            SELECT roster_id,year,month,status,created_at
            FROM roster_runs ORDER BY roster_id DESC
        """,c)

def get_roster_entries(roster_id):
    with get_connection() as c:
        return pd.read_sql_query("""
            SELECT re.entry_id,re.roster_date,e.employee_name,b.brand_name,p.process_name,re.entry_status
            FROM roster_entries re
            LEFT JOIN employees e ON e.employee_id=re.employee_id
            LEFT JOIN brands b ON b.brand_id=re.brand_id
            LEFT JOIN processes p ON p.process_id=re.process_id
            WHERE re.roster_id=? ORDER BY re.roster_date,b.brand_name,p.process_name
        """,c,params=(roster_id,))

def get_roster_issues(roster_id):
    with get_connection() as c:
        return pd.read_sql_query("""
            SELECT issue_date,issue_type,severity,message
            FROM roster_issues WHERE roster_id=? ORDER BY issue_date
        """,c,params=(roster_id,))

def approve_roster(roster_id):
    with get_connection() as c:
        issues=c.execute("""
            SELECT COUNT(*) AS n FROM roster_issues
            WHERE roster_id=? AND severity='Critical'
        """,(roster_id,)).fetchone()["n"]
        if issues:
            raise ValueError(f"Cannot approve: {issues} critical issue(s) remain.")
        c.execute("UPDATE roster_runs SET status='Approved' WHERE roster_id=?",(roster_id,))
        c.execute("INSERT INTO roster_audit(roster_id,action,details) VALUES(?,?,?)",
                  (roster_id,"Approved","Roster approved by operations manager."))

def update_roster_entry(entry_id, employee_id):
    with get_connection() as c:
        row=c.execute("""
            SELECT roster_id,roster_date,brand_id,process_id
            FROM roster_entries WHERE entry_id=?
        """,(entry_id,)).fetchone()
        if not row: raise ValueError("Roster entry not found.")
        status=c.execute("""
            SELECT status FROM availability WHERE employee_id=? AND availability_date=?
        """,(employee_id,row["roster_date"])).fetchone()
        if status and status["status"]!="Available":
            raise ValueError(f"Employee is marked {status['status']} on {row['roster_date']}.")
        c.execute("UPDATE roster_entries SET employee_id=? WHERE entry_id=?",(employee_id,entry_id))
        c.execute("INSERT INTO roster_audit(roster_id,action,details) VALUES(?,?,?)",
                  (row["roster_id"],"Entry changed",f"Entry {entry_id} reassigned to employee {employee_id}"))
