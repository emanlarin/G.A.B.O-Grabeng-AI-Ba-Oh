"""Background checks so Dot can speak up without being asked.

Every few minutes (no AI calls, so it's free):
  - warns you shortly before a meeting
  - flags new important unread emails
Once a day after BRIEF_HOUR it asks the assistant for a morning brief (one AI call).
"""
import logging
import threading
from datetime import datetime

import config
import memory
import tools

log = logging.getLogger("dot.scheduler")

BRIEF_PROMPT = ("Give me my morning brief: today's meetings with times, important unread emails "
                "that need attention, and anything I should prepare. Keep it short.")


class Proactive(threading.Thread):
    def __init__(self, notify, deliver, agent):
        super().__init__(daemon=True, name="dot-proactive")
        self.notify, self.deliver, self.agent = notify, deliver, agent
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        self._stop_event.wait(15)  # let the app settle first
        while not self._stop_event.is_set():
            for step in (self.check_meetings, self.check_emails, self.check_brief):
                try:
                    step()
                except Exception:
                    log.exception("background check failed: %s", step.__name__)
            self._stop_event.wait(config.CHECK_MINUTES * 60)

    def check_meetings(self):
        now = datetime.now().astimezone()
        for ev in tools.upcoming_events(config.REMINDER_MINUTES):
            key = f"event:{ev['id']}:{ev['start']}"
            if memory.was_notified(key):
                continue
            memory.mark_notified(key)
            mins = max(1, int((tools.parse_dt(ev["start"]) - now).total_seconds() // 60))
            extra = f" ({ev['location']})" if ev["location"] else ""
            self.notify(f"Reminder: \"{ev['title']}\" starts in {mins} min{extra}.")

    def check_emails(self):
        new = []
        for m in tools.important_unread(5):
            key = f"mail:{m['id']}"
            if memory.was_notified(key):
                continue
            memory.mark_notified(key)
            new.append(m)
        for m in new[:3]:
            self.notify(f"Important email from {m['from']}: {m['subject']}")
        if len(new) > 3:
            self.notify(f"...and {len(new) - 3} more important unread emails.")

    def check_brief(self):
        now = datetime.now()
        if not (config.BRIEF_HOUR <= now.hour < 13):
            return
        key = f"brief:{now:%Y-%m-%d}"
        if memory.was_notified(key):
            return
        memory.mark_notified(key)
        self.deliver("Good morning. Here's your brief:\n\n" + self.agent.ask(BRIEF_PROMPT))
