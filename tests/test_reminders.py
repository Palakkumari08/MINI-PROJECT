from datetime import datetime
import tempfile
import unittest
from pathlib import Path

from reminders.manager import ReminderManager


class TestReminderManager(unittest.TestCase):
    def test_add_due_upcoming_done_and_snooze_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "reminders.json"
            mgr = ReminderManager(storage_path=path)

            med = mgr.add_reminder(
                title="Morning BP tablet",
                time_str="08:00",
                category="medicine",
                notes="Take with warm water",
            )
            walk = mgr.add_reminder(
                title="Morning walk",
                time_str="09:15",
                category="routine",
            )
            dinner = mgr.add_reminder(
                title="Dinner",
                time_str="19:30",
                category="routine",
            )

            now = datetime(2026, 11, 27, 8, 30)
            self.assertEqual(med.status(now=now), "due")
            self.assertEqual(walk.status(now=now, upcoming_minutes=60), "upcoming")
            self.assertEqual(dinner.status(now=now, upcoming_minutes=60), "later")

            prompt_lines = mgr.format_for_prompt(now=now, upcoming_minutes=60)
            self.assertTrue(any("DUE NOW (medicine, 08:00): Morning BP tablet" in line for line in prompt_lines))
            self.assertTrue(any("UPCOMING SOON (routine, 09:15): Morning walk" in line for line in prompt_lines))

            self.assertTrue(mgr.snooze(med.id, minutes=15, now=now))
            self.assertEqual(med.status(now=now), "snoozed")

            self.assertTrue(mgr.mark_done(med.id, now=now))
            self.assertEqual(med.status(now=now), "completed")

            reloaded = ReminderManager(storage_path=path)
            reloaded_med = [r for r in reloaded.reminders if r.id == med.id][0]
            self.assertEqual(reloaded_med.status(now=now), "completed")

    def test_invalid_time_and_seed_sample_routine(self):
        with tempfile.TemporaryDirectory() as tmp:
            mgr = ReminderManager(storage_path=Path(tmp) / "reminders.json")
            with self.assertRaises(ValueError):
                mgr.add_reminder("Bad time", "25:99")

            count = mgr.seed_sample_routine()
            self.assertGreaterEqual(count, 4)
            self.assertEqual(mgr.seed_sample_routine(), 0)


if __name__ == "__main__":
    unittest.main()
