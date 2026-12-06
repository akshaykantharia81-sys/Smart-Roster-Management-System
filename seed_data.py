"""Idempotent demo dataset: 30 employees, 5 pods, 10 brands, 4 processes."""
from database import create_tables, get_connection, set_process_rule, add_public_holiday

EMPLOYEES_PER_POD = 6
PODS = ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]
BRANDS = ["Northstar", "UrbanNest", "PureGlow", "FitFuel", "DailyBite",
          "PetHaven", "LumaHome", "GreenBasket", "NovaWear", "AeroCare"]
PROCESSES = ["Customer Support", "Abandoned Cart Conversions", "Retention", "NDR"]

def seed_demo_data():
    create_tables()
    with get_connection() as c:
        for pod_id, pod_name in enumerate(PODS, 1):
            c.execute("INSERT OR IGNORE INTO pods(pod_id,pod_name) VALUES(?,?)",
                      (pod_id,pod_name))
        # Insert employees; one lead per pod. Weekly off pattern varies across team.
        names = [
            "Aarav Shah","Diya Patel","Kabir Mehta","Anaya Desai","Vivaan Joshi","Isha Shah",
            "Arjun Nair","Saanvi Rao","Reyansh Gupta","Myra Kulkarni","Advait Jain","Kiara Shah",
            "Ishaan Verma","Aadhya Iyer","Rudra Kapoor","Sara Khan","Atharv Das","Navya Menon",
            "Dhruv Sethi","Pari Malhotra","Vihaan Bose","Tara Reddy","Ayaan Gill","Riya Shah",
            "Krish Bhat","Mira Thomas","Yuvaan Roy","Aisha Fernandes","Neil Dutta","Zoya Merchant"
        ]
        for i, name in enumerate(names, 1):
            pod_id = ((i-1)//EMPLOYEES_PER_POD)+1
            weekly_off = (i-1) % 7
            c.execute("""
                INSERT OR IGNORE INTO employees
                (employee_id,employee_name,pod_id,is_pod_lead,weekly_off_day)
                VALUES(?,?,?,?,?)
            """, (100+i,name,pod_id,int((i-1)%6==0),weekly_off))
            if (i-1)%6==0:
                c.execute("UPDATE pods SET pod_lead_id=? WHERE pod_id=?", (100+i,pod_id))
        for i, name in enumerate(PROCESSES,1):
            c.execute("INSERT OR IGNORE INTO processes(process_id,process_name) VALUES(?,?)",(i,name))
        for i, name in enumerate(BRANDS,1):
            c.execute("INSERT OR IGNORE INTO brands(brand_id,brand_name) VALUES(?,?)",(i,name))
        # 8/10 brands single-resource; 2 multi-resource brands.
        # Single-resource brands: one dedicated employee handles all processes.
        assignment_id = c.execute("SELECT COALESCE(MAX(assignment_id),0)+1 FROM assignments").fetchone()[0]
        for brand_id in range(1,11):
            if brand_id <= 8:
                employee_id = 100 + brand_id
                process_ids = [1,2,3,4]
                for process_id in process_ids:
                    c.execute("""
                        INSERT OR IGNORE INTO assignments(employee_id,process_id,brand_id)
                        VALUES(?,?,?)
                    """,(employee_id,process_id,brand_id))
            else:
                # Multiple employees, separate processes; one shared process on brand 10.
                team = [100+brand_id, 100+brand_id+10, 100+brand_id+20]
                mapping = [(team[0],1),(team[1],2),(team[2],3),(team[1],4)]
                for employee_id, process_id in mapping:
                    c.execute("""
                        INSERT OR IGNORE INTO assignments(employee_id,process_id,brand_id)
                        VALUES(?,?,?)
                    """,(employee_id,process_id,brand_id))
        # Process-specific calendars: CS daily, ACC weekdays + Saturday (not Sunday), 
        # Retention weekdays only, NDR daily except public holidays. Min coverage mostly 1.
        for brand_id in range(1,11):
            for process_id in range(1,5):
                if process_id == 1:
                    sunday, holidays, weekdays = 1, 1, 1
                elif process_id == 2:
                    sunday, holidays, weekdays = 0, 0, 1
                elif process_id == 3:
                    sunday, holidays, weekdays = 0, 0, 1
                else:
                    sunday, holidays, weekdays = 1, 0, 1
                c.execute("""
                    INSERT OR IGNORE INTO brand_process_rules
                    (brand_id,process_id,operates_sunday,operates_public_holidays,operates_weekdays,min_staff)
                    VALUES(?,?,?,?,?,1)
                """,(brand_id,process_id,sunday,holidays,weekdays))
        # Some processes need two resources to demonstrate coverage requirements.
        c.execute("""
            UPDATE brand_process_rules SET min_staff=2
            WHERE brand_id IN (9,10) AND process_id=1
        """)
        # Sample public holidays for demonstration.
        c.execute("""
            INSERT OR IGNORE INTO public_holidays(holiday_date,holiday_name)
            VALUES ('2026-12-25','Christmas Day')
        """)
    # Example planned leaves in Dec 2026 (only inserted if not already configured).
    with get_connection() as c:
        c.execute("""
            INSERT OR IGNORE INTO availability(employee_id,availability_date,status,notes)
            VALUES (101,'2026-12-07','Leave','Sample planned leave')
        """)
        c.execute("""
            INSERT OR IGNORE INTO availability(employee_id,availability_date,status,notes)
            VALUES (109,'2026-12-15','Comp-off','Sample comp-off')
        """)
    return {"employees":30,"pods":5,"brands":10,"processes":4}

if __name__ == "__main__":
    print(seed_demo_data())
