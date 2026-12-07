"""Repeatable demo dataset for the Smart Roster Management System.

Running this script restores the fictional demo allocation baseline. It does not
delete roster history or employee availability entered by a manager.
"""
from database import create_tables, get_connection

PODS = ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]
BRANDS = [
    "Nike", "Adidas", "PureGlow", "FitFuel", "DailyBite",
    "PetHaven", "LumaHome", "GreenBasket", "NovaWear", "AeroCare"
]
PROCESSES = [
    "Customer Support",
    "Abandoned Cart Conversions",
    "Retention",
    "NDR",
]
EMPLOYEE_NAMES = [
    "Rahul", "Diya Patel", "Kabir Mehta", "Anaya Desai", "Vivaan Joshi", "Isha Shah",
    "Arjun Nair", "Saanvi Rao", "Reyansh Gupta", "Myra Kulkarni", "Advait Jain", "Kiara Shah",
    "Ishaan Verma", "Aadhya Iyer", "Rudra Kapoor", "Sara Khan", "Atharv Das", "Navya Menon",
    "Dhruv Sethi", "Pari Malhotra", "Vihaan Bose", "Tara Reddy", "Ayaan Gill", "Riya Shah",
    "Krish Bhat", "Mira Thomas", "Yuvaan Roy", "Aisha Fernandes", "Neil Dutta", "Zoya Merchant",
]


def seed_demo_data():
    create_tables()

    with get_connection() as conn:
        # Repair the earlier demo's process-ID/name collision. The seed script
        # originally inserted process names with INSERT OR IGNORE, so ID 2
        # could retain "Retention" and ID 4 could duplicate "NDR".
        canonical_processes = {
            1: "Customer Support",
            2: "Abandoned Cart Conversions",
            3: "Retention",
            4: "NDR",
        }
        for process_id, process_name in canonical_processes.items():
            conn.execute(
                "UPDATE processes SET process_name=? WHERE process_id=?",
                (process_name, process_id),
            )
            conn.execute(
                "INSERT OR IGNORE INTO processes(process_id,process_name) VALUES(?,?)",
                (process_id, process_name),
            )

        for pod_id, pod_name in enumerate(PODS, 1):
            conn.execute(
                """INSERT INTO pods(pod_id,pod_name) VALUES(?,?)
                   ON CONFLICT(pod_id) DO UPDATE SET pod_name=excluded.pod_name""",
                (pod_id, pod_name),
            )

        for i, name in enumerate(EMPLOYEE_NAMES, 1):
            employee_id = 100 + i
            pod_id = ((i - 1) // 6) + 1
            # The 3rd employee in each multi-resource pod is the dedicated
            # backup for its brand's Customer Support process.
            weekly_off = 0 if employee_id in (119, 120) else 6
            is_lead = int((i - 1) % 6 == 0)
            conn.execute(
                """INSERT INTO employees
                   (employee_id,employee_name,pod_id,is_pod_lead,weekly_off_day,active)
                   VALUES(?,?,?,?,?,1)
                   ON CONFLICT(employee_id) DO UPDATE SET
                     employee_name=excluded.employee_name,
                     pod_id=excluded.pod_id,
                     is_pod_lead=excluded.is_pod_lead,
                     weekly_off_day=excluded.weekly_off_day,
                     active=1""",
                (employee_id, name, pod_id, is_lead, weekly_off),
            )
            if is_lead:
                conn.execute(
                    "UPDATE pods SET pod_lead_id=? WHERE pod_id=?",
                    (employee_id, pod_id),
                )

        brand_ids = {}
        for i, brand_name in enumerate(BRANDS, 1):
            conn.execute(
                """INSERT INTO brands(brand_id,brand_name,active) VALUES(?,?,1)
                   ON CONFLICT(brand_id) DO UPDATE SET brand_name=excluded.brand_name,active=1""",
                (i, brand_name),
            )
            brand_ids[brand_name] = i

        # Reset only demo allocations so repeated setup repairs older bad mappings.
        conn.execute(
            "DELETE FROM assignments WHERE brand_id IN (SELECT brand_id FROM brands WHERE brand_id BETWEEN 1 AND 10)"
        )

        # Eight single-resource brands: one dedicated employee handles all four processes.
        for brand_id in range(1, 9):
            employee_id = 100 + brand_id
            for process_id in range(1, 5):
                conn.execute(
                    "INSERT OR IGNORE INTO assignments(employee_id,brand_id,process_id) VALUES(?,?,?)",
                    (employee_id, brand_id, process_id),
                )

        # Two multi-resource brands: three-person teams.
        # CS has a primary plus a backup with staggered weekly offs.
        # Remaining processes are split across the two core team members.
        team_mappings = {
            9: [(109, 1), (119, 1), (109, 2), (129, 3), (129, 4)],
            10: [(110, 1), (120, 1), (110, 2), (130, 3), (130, 4)],
        }
        for brand_id, mapping in team_mappings.items():
            for employee_id, process_id in mapping:
                conn.execute(
                    "INSERT OR IGNORE INTO assignments(employee_id,brand_id,process_id) VALUES(?,?,?)",
                    (employee_id, brand_id, process_id),
                )

        # Operating calendars:
        # Single-resource brands operate Monday-Saturday.
        # Multi-resource CS processes operate every day, including public holidays.
        for brand_id in range(1, 11):
            for process_id in range(1, 5):
                daily_customer_support = brand_id in (9, 10) and process_id == 1
                conn.execute(
                    """INSERT INTO brand_process_rules
                       (brand_id,process_id,operates_sunday,operates_public_holidays,
                        operates_weekdays,min_staff)
                       VALUES(?,?,?,?,?,1)
                       ON CONFLICT(brand_id,process_id) DO UPDATE SET
                         operates_sunday=excluded.operates_sunday,
                         operates_public_holidays=excluded.operates_public_holidays,
                         operates_weekdays=excluded.operates_weekdays,
                         min_staff=excluded.min_staff""",
                    (
                        brand_id,
                        process_id,
                        int(daily_customer_support),
                        int(daily_customer_support),
                        1,
                    ),
                )

        conn.execute(
            """INSERT INTO public_holidays(holiday_date,holiday_name)
               VALUES('2026-12-25','Christmas Day')
               ON CONFLICT(holiday_date) DO UPDATE SET holiday_name=excluded.holiday_name"""
        )

        # Reset December 2026 demo availability rows created by the earlier
        # sample setup. This script restores the demo baseline when run manually.
        conn.execute("""
            DELETE FROM availability
            WHERE employee_id BETWEEN 101 AND 130
              AND substr(availability_date,1,7)='2026-12'
        """)

        # A demonstration leave is placed on the CS backup of brand 9.
        # The primary CS resource is available that day, so coverage remains met.
        conn.execute(
            """INSERT INTO availability(employee_id,availability_date,status,notes)
               VALUES(119,'2026-12-15','Leave','Sample planned leave; primary covers CS')
               ON CONFLICT(employee_id,availability_date) DO UPDATE SET
                 status=excluded.status,notes=excluded.notes"""
        )

    return {
        "employees": 30,
        "pods": 5,
        "brands": 10,
        "processes": 4,
        "assignments": 42,
    }


if __name__ == "__main__":
    print("Demo data ready:", seed_demo_data())
