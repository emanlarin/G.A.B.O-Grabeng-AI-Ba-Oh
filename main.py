"""Dot - a personal assistant that floats on your desktop.

    python main.py          start Dot
    python main.py --auth   only connect your Google account, then exit
"""
import logging
import sys

import config

logging.basicConfig(
    filename=str(config.LOG_FILE),
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("dot")


def connect_google():
    import google_auth
    google_auth.get_credentials()
    google_auth.calendar_service().events().list(calendarId="primary", maxResults=1).execute()
    print("Google account connected. You can now run Start_Dot.bat.")


def main():
    if "--auth" in sys.argv:
        connect_google()
        return

    try:  # crisp text on high-DPI Windows screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    try:  # makes the taskbar treat this as its own app, not "Python"
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Gabo.Assistant")
    except Exception:
        pass

    from agent import Agent
    from scheduler import Proactive
    from ui import DotUI

    ui = DotUI()
    ui.agent = Agent(confirm=ui.confirm)

    background = Proactive(ui.notify, ui.deliver, ui.agent)
    ui.on_quit.append(background.stop)
    if config.TOKEN_FILE.exists() and config.HAS_LLM:
        background.start()
    else:
        log.info("Background checks disabled until Google is connected and an API key is set.")

    try:
        from pynput import keyboard
        hotkeys = keyboard.GlobalHotKeys({config.HOTKEY: ui.request_toggle})
        hotkeys.start()
        ui.on_quit.append(hotkeys.stop)
    except Exception:
        log.exception("Global hotkey unavailable (the dot still works with the mouse).")

    ui.run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        log.exception("fatal error")
        raise
