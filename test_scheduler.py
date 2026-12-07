import unittest
from collections import defaultdict
from database import create_tables
from scheduler import generate_monthly_roster

class TimeSlotSchedulerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        create_tables()

    def test_employee_assignments_do_not_overlap(self):
        roster, _, _, _ = generate_monthly_roster(2026, 12)
        by_employee_day = defaultdict(list)
        for row in roster:
            by_employee_day[(row["employee_id"], row["date"])].append(
                (row["start_time"], row["end_time"])
            )
        for entries in by_employee_day.values():
            entries.sort()
            for previous, current in zip(entries, entries[1:]):
                self.assertGreaterEqual(current[0], previous[1])

    def test_each_team_uses_one_shared_slot(self):
        roster, _, _, _ = generate_monthly_roster(2026, 12)
        team_slots = defaultdict(set)
        for row in roster:
            team_slots[(row["date"], row["brand_id"], row["process_id"])].add(
                (row["start_time"], row["end_time"])
            )
        for slots in team_slots.values():
            self.assertEqual(len(slots), 1)

    def test_daily_window_and_break(self):
        roster, _, _, _ = generate_monthly_roster(2026, 12)
        for row in roster:
            self.assertIn((row["start_time"], row["end_time"]), {
                ("09:00", "11:00"), ("11:00", "13:00"),
                ("14:00", "16:00"), ("16:00", "18:00")
            })
            self.assertEqual(row["break_minutes"], 60)

if __name__ == "__main__":
    unittest.main()
