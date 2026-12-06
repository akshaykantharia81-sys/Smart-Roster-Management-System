import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).with_name("roster.db")
VALID_AVAILABILITY_STATUSES = ["Available", "Weekly Off", "Leave", "Holiday", "Comp-off"]

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def _add_column(conn, table, column, definition):
    columns = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

def create_tables():
    with get_connection() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS pods(
            pod_id INTEGER PRIMARY KEY,
            pod_name TEXT NOT NULL UNIQUE,
            pod_lead_id INTEGER
        );
        CREATE TABLE IF NOT EXISTS employees(
            employee_id INTEGER PRIMARY KEY,
            employee_name TEXT NOT NULL,
            pod_id INTEGER NOT NULL REFERENCES pods(pod_id),
            is_pod_lead INTEGER NOT NULL DEFAULT 0,
            weekly_off_day INTEGER NOT NULL DEFAULT 6,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS brands(
            brand_id INTEGER PRIMARY KEY,
            brand_name TEXT NOT NULL UNIQUE,
            active INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS processes(
            process_id INTEGER PRIMARY KEY,
            process_name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE IF NOT EXISTS assignments(
            assignment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
            process_id INTEGER NOT NULL REFERENCES processes(process_id),
            brand_id INTEGER NOT NULL REFERENCES brands(brand_id),
            UNIQUE(employee_id, process_id, brand_id)
        );
        CREATE TABLE IF NOT EXISTS availability(
            availability_id INTEGER PRIMARY KEY AUTOINCREMENT,
            employee_id INTEGER NOT NULL REFERENCES employees(employee_id),
            availability_date TEXT NOT NULL,
            status TEXT NOT NULL,
            notes TEXT,
            UNIQUE(employee_id, availability_date)
        );
        CREATE TABLE IF NOT EXISTS brand_process_rules(
            rule_id INTEGER PRIMARY KEY AUTOINCREMENT,
            brand_id INTEGER NOT NULL REFERENCES brands(brand_id),
            process_id INTEGER NOT NULL REFERENCES processes(process_id),
            operates_sunday INTEGER NOT NULL DEFAULT 0,
            operates_public_holidays INTEGER NOT NULL DEFAULT 0,
            operates_weekdays INTEGER NOT NULL DEFAULT 1,
            min_staff INTEGER NOT NULL DEFAULT 1,
            UNIQUE(brand_id, process_id)
        );
        CREATE TABLE IF NOT EXISTS public_holidays(
            holiday_date TEXT PRIMARY KEY,
            holiday_name TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS roster_runs(
            roster_id INTEGER PRIMARY KEY AUTOINCREMENT,
            year INTEGER NOT NULL,
            month INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'Draft',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(year, month, roster_id)
        );
        CREATE TABLE IF NOT EXISTS roster_entries(
            entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
            roster_id INTEGER NOT NULL REFERENCES roster_runs(roster_id) ON DELETE CASCADE,
            roster_date TEXT NOT NULL,
            employee_id INTEGER REFERENCES employees(employee_id),
            brand_id INTEGER REFERENCES brands(brand_id),
            process_id INTEGER REFERENCES processes(process_id),
            entry_status TEXT NOT NULL DEFAULT 'Assigned',
            notes TEXT
        );
        CREATE TABLE IF NOT EXISTS roster_issues(
            issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
            roster_id INTEGER NOT NULL REFERENCES roster_runs(roster_id) ON DELETE CASCADE,
            issue_date TEXT NOT NULL,
            brand_id INTEGER REFERENCES brands(brand_id),
            process_id INTEGER REFERENCES processes(process_id),
            issue_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            message TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS roster_audit(
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            roster_id INTEGER NOT NULL REFERENCES roster_runs(roster_id) ON DELETE CASCADE,
            action TEXT NOT NULL,
            details TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        # Preserve old text-based roster snapshots, then install relational entries.
        entry_columns = [r["name"] for r in c.execute("PRAGMA table_info(roster_entries)")]
        if entry_columns and "employee_id" not in entry_columns:
            c.execute("ALTER TABLE roster_entries RENAME TO roster_entries_legacy")
            c.execute("""
                CREATE TABLE roster_entries(
                    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    roster_id INTEGER NOT NULL REFERENCES roster_runs(roster_id) ON DELETE CASCADE,
                    roster_date TEXT NOT NULL,
                    employee_id INTEGER REFERENCES employees(employee_id),
                    brand_id INTEGER REFERENCES brands(brand_id),
                    process_id INTEGER REFERENCES processes(process_id),
                    entry_status TEXT NOT NULL DEFAULT 'Assigned',
                    notes TEXT
                )
            """)
        # Migrate earlier versions safely.
        _add_column(c, "employees", "weekly_off_day", "INTEGER NOT NULL DEFAULT 6")
        _add_column(c, "employees", "active", "INTEGER NOT NULL DEFAULT 1")
        _add_column(c, "brands", "active", "INTEGER NOT NULL DEFAULT 1")
        _add_column(c, "availability", "notes", "TEXT")
        c.execute("CREATE INDEX IF NOT EXISTS idx_availability_employee_date ON availability(employee_id, availability_date)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_assignments_brand_process ON assignments(brand_id, process_id)")
        # Deduplicate older seed/test rows before enforcing idempotent assignment creation.
        c.execute("""
            DELETE FROM assignments
            WHERE assignment_id NOT IN (
                SELECT MIN(assignment_id) FROM assignments
                GROUP BY employee_id, process_id, brand_id
            )
        """)
        c.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_employee_brand_process
            ON assignments(employee_id, process_id, brand_id)
        """)

def validate_availability_status(status):
    return status in VALID_AVAILABILITY_STATUSES

def set_availability(employee_id, date_text, status, notes=None):
    if not validate_availability_status(status):
        raise ValueError(f"Invalid availability status: {status}")
    with get_connection() as c:
        c.execute("""
            INSERT INTO availability(employee_id, availability_date, status, notes)
            VALUES(?,?,?,?)
            ON CONFLICT(employee_id, availability_date)
            DO UPDATE SET status=excluded.status, notes=excluded.notes
        """, (employee_id, date_text, status, notes))

def get_availability_status(employee_id, date_text):
    with get_connection() as c:
        row = c.execute("""
            SELECT status FROM availability
            WHERE employee_id=? AND availability_date=?
        """, (employee_id, date_text)).fetchone()
    return row["status"] if row else "Available"

def update_availability_status(employee_id, date_text, status):
    set_availability(employee_id, date_text, status)

def initialize_month_availability(employee_id, year, month):
    import calendar
    with get_connection() as c:
        for day in range(1, calendar.monthrange(year, month)[1] + 1):
            d = f"{year}-{month:02d}-{day:02d}"
            c.execute("""
                INSERT OR IGNORE INTO availability(employee_id, availability_date, status)
                VALUES(?, ?, 'Available')
            """, (employee_id, d))

def list_employees():
    with get_connection() as c:
        return [dict(r) for r in c.execute("""
            SELECT e.*, p.pod_name FROM employees e
            JOIN pods p ON p.pod_id=e.pod_id
            WHERE e.active=1 ORDER BY e.employee_id
        """)]

def list_assignments():
    with get_connection() as c:
        return [dict(r) for r in c.execute("""
            SELECT a.assignment_id, a.employee_id, e.employee_name,
                   a.brand_id, b.brand_name, a.process_id, p.process_name
            FROM assignments a
            JOIN employees e ON e.employee_id=a.employee_id
            JOIN brands b ON b.brand_id=a.brand_id
            JOIN processes p ON p.process_id=a.process_id
            ORDER BY b.brand_name, p.process_name, e.employee_name
        """)]

def change_assignment(assignment_id, employee_id):
    with get_connection() as c:
        c.execute("UPDATE assignments SET employee_id=? WHERE assignment_id=?",
                  (employee_id, assignment_id))

def add_employee(employee_name, pod_id, weekly_off_day=6, is_pod_lead=False):
    with get_connection() as c:
        cur = c.execute("""
            INSERT INTO employees(employee_name,pod_id,weekly_off_day,is_pod_lead)
            VALUES(?,?,?,?)
        """, (employee_name, pod_id, weekly_off_day, int(is_pod_lead)))
        return cur.lastrowid

def add_brand(brand_name):
    with get_connection() as c:
        cur = c.execute("INSERT INTO brands(brand_name) VALUES(?)", (brand_name,))
        return cur.lastrowid

def add_assignment(employee_id, brand_id, process_id):
    with get_connection() as c:
        c.execute("""
            INSERT OR IGNORE INTO assignments(employee_id,brand_id,process_id)
            VALUES(?,?,?)
        """, (employee_id, brand_id, process_id))

def set_process_rule(brand_id, process_id, sunday, public_holidays, weekdays=True, min_staff=1):
    if min_staff < 1:
        raise ValueError("Minimum staffing must be at least 1")
    with get_connection() as c:
        c.execute("""
            INSERT INTO brand_process_rules
            (brand_id,process_id,operates_sunday,operates_public_holidays,operates_weekdays,min_staff)
            VALUES(?,?,?,?,?,?)
            ON CONFLICT(brand_id,process_id) DO UPDATE SET
            operates_sunday=excluded.operates_sunday,
            operates_public_holidays=excluded.operates_public_holidays,
            operates_weekdays=excluded.operates_weekdays,
            min_staff=excluded.min_staff
        """, (brand_id,process_id,int(sunday),int(public_holidays),int(weekdays),min_staff))

def list_rules():
    with get_connection() as c:
        return [dict(r) for r in c.execute("""
            SELECT r.*, b.brand_name, p.process_name
            FROM brand_process_rules r
            JOIN brands b ON b.brand_id=r.brand_id
            JOIN processes p ON p.process_id=r.process_id
            ORDER BY b.brand_name,p.process_name
        """)]

def add_public_holiday(date_text, name):
    with get_connection() as c:
        c.execute("""
            INSERT INTO public_holidays(holiday_date,holiday_name) VALUES(?,?)
            ON CONFLICT(holiday_date) DO UPDATE SET holiday_name=excluded.holiday_name
        """, (date_text,name))

def list_public_holidays(year=None, month=None):
    query="SELECT * FROM public_holidays"
    params=[]
    if year and month:
        query += " WHERE substr(holiday_date,1,7)=?"
        params.append(f"{year}-{month:02d}")
    query += " ORDER BY holiday_date"
    with get_connection() as c:
        return [dict(r) for r in c.execute(query,params)]

def list_pods():
    with get_connection() as c:
        return [dict(r) for r in c.execute("SELECT * FROM pods ORDER BY pod_id")]

def list_brands():
    with get_connection() as c:
        return [dict(r) for r in c.execute("SELECT * FROM brands WHERE active=1 ORDER BY brand_name")]

def list_processes():
    with get_connection() as c:
        return [dict(r) for r in c.execute("SELECT * FROM processes ORDER BY process_name")]
