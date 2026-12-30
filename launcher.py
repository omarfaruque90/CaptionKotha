"""CaptionKotha desktop launcher.

Double-clicking the packaged app starts the local studio and opens it
in the default browser. No Python or FFmpeg install is needed by the user
when using the packaged release.
"""
import threading
import time
import webbrowser

import uvicorn

from backend.app import app

URL = "http://127.0.0.1:8765"


def open_browser() -> None:
    time.sleep(1.2)
    webbrowser.open(URL)


if __name__ == "__main__":
    print("CaptionKotha cholche:", URL)
    print("Bondho korte ei window bondho koro.")
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=8765, log_level="warning")
