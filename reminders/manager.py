"""Medicine and daily routine reminder manager for dementia care.

Helps caregivers configure recurring or one-time reminders for medications,
meals, hydration, walks, and appointments, and tracks today's completion and
snooze status locally.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
from uuid import uuid4


DEFAULT_REMINDERS_PATH = Path("data/clara_reminders.json")
VALID_CATEGORIES = ("medicine", "routine", "appointment")


def parse_hhmm(time_str: str) -> tuple[int, int]:
    """Validate and parse a 24-hour 'HH:MM' time string."""
    parts = time_str.strip().split(":")
    if len(parts) != 2:
        raise ValueError("Time must be in HH:MM format (e.g. 08:30).")
    hour, minute = int(parts[0]), int(parts[1])
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError("Hour must be 0-23 and minute must be 0-59.")
    return hour, minute


@dataclass
class Reminder:
    """A single medicine or daily routine reminder."""

    id: str
    title: str
    category: str
    time_str: str
    notes: str = ""
    repeat_daily: bool = True
    enabled: bool = True
    last_acknowledged_date: str | None = None
    snoozed_until: str | None = None

    def scheduled_datetime(self, now: datetime) -> datetime:
        """Return today's scheduled datetime for this reminder."""
        hour, minute = parse_hhmm(self.time_str)
        return now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    def is_completed_today(self, now: datetime) -> bool:
        """Check whether this reminder has already been acknowledged today."""
        return self.last_acknowledged_date == now.strftime("%Y-%m-%d")

    def is_snoozed(self, now: datetime) -> bool:
        """Check whether this reminder is currently snoozed."""
        if not self.snoozed_until:
            return False
        try:
            until = datetime.fromisoformat(self.snoozed_until)
        except ValueError:
            return False
        return now < until

    def status(self, now: datetime | None = None, upcoming_minutes: int = 60) -> str:
        """Return one of: 'disabled', 'completed', 'snoozed', 'due', 'upcoming', 'later'."""
        now = now or datetime.now()
        if not self.enabled:
            return "disabled"
        if self.is_completed_today(now):
            return "completed"
        if self.is_snoozed(now):
            return "snoozed"

        scheduled = self.scheduled_datetime(now)
        if now >= scheduled:
            return "due"
        if scheduled - now <= timedelta(minutes=upcoming_minutes):
            return "upcoming"
        return "later"


class ReminderManager:
    """Local JSON-backed manager for medicine and daily routine reminders."""

    def __init__(self, storage_path: str | Path = DEFAULT_REMINDERS_PATH) -> None:
        self.storage_path = Path(storage_path)
        self.reminders: list[Reminder] = []
        self.load()

    def load(self) -> None:
        """Load reminders from JSON storage."""
        if not self.storage_path.exists():
            self.reminders = []
            return

        try:
            raw = json.loads(self.storage_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self.reminders = []
            return

        loaded: list[Reminder] = []
        for item in raw.get("reminders", []):
            if isinstance(item, dict) and item.get("title") and item.get("time_str"):
                loaded.append(Reminder(**item))
        self.reminders = loaded

    def save(self) -> None:
        """Persist reminders to JSON storage."""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"reminders": [asdict(r) for r in self.reminders]}
        self.storage_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def add_reminder(
        self,
        title: str,
        time_str: str,
        category: str = "medicine",
        notes: str = "",
        repeat_daily: bool = True,
    ) -> Reminder:
        """Create and store a new medicine or daily routine reminder."""
        cleaned_title = " ".join(title.strip().split())
        if not cleaned_title:
            raise ValueError("Reminder title cannot be empty.")

        hour, minute = parse_hhmm(time_str)
        normalized_time = f"{hour:02d}:{minute:02d}"
        normalized_cat = category.strip().lower()
        if normalized_cat not in VALID_CATEGORIES:
            normalized_cat = "routine"

        reminder = Reminder(
            id=uuid4().hex[:8],
            title=cleaned_title,
            category=normalized_cat,
            time_str=normalized_time,
            notes=notes.strip(),
            repeat_daily=repeat_daily,
        )
        self.reminders.append(reminder)
        self.reminders.sort(key=lambda r: r.time_str)
        self.save()
        return reminder

    def _find(self, reminder_id: str) -> Reminder | None:
        for reminder in self.reminders:
            if reminder.id == reminder_id:
                return reminder
        return None

    def mark_done(self, reminder_id: str, now: datetime | None = None) -> bool:
        """Mark a reminder completed for today."""
        now = now or datetime.now()
        reminder = self._find(reminder_id)
        if not reminder:
            return False

        reminder.last_acknowledged_date = now.strftime("%Y-%m-%d")
        reminder.snoozed_until = None
        if not reminder.repeat_daily:
            reminder.enabled = False
        self.save()
        return True

    def snooze(
        self,
        reminder_id: str,
        minutes: int = 15,
        now: datetime | None = None,
    ) -> bool:
        """Snooze a reminder for the given number of minutes."""
        now = now or datetime.now()
        reminder = self._find(reminder_id)
        if not reminder:
            return False

        until = now + timedelta(minutes=max(1, minutes))
        reminder.snoozed_until = until.isoformat(timespec="seconds")
        self.save()
        return True

    def set_enabled(self, reminder_id: str, enabled: bool) -> bool:
        """Enable or disable a reminder."""
        reminder = self._find(reminder_id)
        if not reminder:
            return False
        reminder.enabled = enabled
        self.save()
        return True

    def delete_reminder(self, reminder_id: str) -> bool:
        """Delete a reminder by id."""
        before = len(self.reminders)
        self.reminders = [r for r in self.reminders if r.id != reminder_id]
        changed = len(self.reminders) != before
        if changed:
            self.save()
        return changed

    def get_due_and_upcoming(
        self,
        now: datetime | None = None,
        upcoming_minutes: int = 60,
    ) -> tuple[list[Reminder], list[Reminder]]:
        """Return `(due_reminders, upcoming_reminders)` sorted by scheduled time."""
        now = now or datetime.now()
        due: list[Reminder] = []
        upcoming: list[Reminder] = []

        for reminder in sorted(self.reminders, key=lambda r: r.time_str):
            state = reminder.status(now=now, upcoming_minutes=upcoming_minutes)
            if state == "due":
                due.append(reminder)
            elif state == "upcoming":
                upcoming.append(reminder)

        return due, upcoming

    def format_for_prompt(
        self,
        now: datetime | None = None,
        upcoming_minutes: int = 60,
    ) -> list[str]:
        """Format due and upcoming reminders as gentle cues for Clara's prompt."""
        now = now or datetime.now()
        due, upcoming = self.get_due_and_upcoming(
            now=now,
            upcoming_minutes=upcoming_minutes,
        )
        lines: list[str] = []
        for r in due:
            detail = f" — {r.notes}" if r.notes else ""
            lines.append(
                f"DUE NOW ({r.category}, {r.time_str}): {r.title}{detail}"
            )
        for r in upcoming:
            detail = f" — {r.notes}" if r.notes else ""
            lines.append(
                f"UPCOMING SOON ({r.category}, {r.time_str}): {r.title}{detail}"
            )
        return lines

    def seed_sample_routine(self) -> int:
        """Populate a gentle starter medicine & daily routine schedule if empty."""
        if self.reminders:
            return 0

        samples = [
            ("Morning blood pressure medicine", "08:00", "medicine", "Take 1 tablet with warm water after breakfast."),
            ("Healthy breakfast", "08:30", "routine", "Eat calmly and take your time."),
            ("Mid-morning water break", "11:00", "routine", "Drink one full glass of water."),
            ("Afternoon lunch & vitamin", "13:00", "medicine", "Take Vitamin D after lunch."),
            ("Gentle evening walk", "17:30", "routine", "Short 15-minute walk with family or caregiver."),
            ("Night medicine before sleep", "21:00", "medicine", "Take evening medicine and prepare to rest."),
        ]
        for title, time_str, category, notes in samples:
            self.add_reminder(
                title=title,
                time_str=time_str,
                category=category,
                notes=notes,
                repeat_daily=True,
            )
        return len(samples)
