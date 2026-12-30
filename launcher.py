"""CaptionKotha desktop launcher.

Double-clicking the packaged app opens CaptionKotha in its own app
window. No browser opens. The studio still runs locally on this
computer, nothing is uploaded anywhere.
"""
import os
import threading
import time

import uvicorn

from backend.app import app

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"


def run_server() -> None:
    host = os.environ.get("CAPTIONKOTHA_HOST", "127.0.0.1")
    uvicorn.run(app, host=host, port=PORT, log_level="warning")


if __name__ == "__main__":
    threading.Thread(target=run_server, daemon=True).start()
    time.sleep(1.2)
    try:
        import webview

        webview.create_window(
            "CaptionKotha",
            URL,
            width=1400,
            height=900,
            min_size=(900, 640),
        )
        webview.start()
    except Exception:
        # No native window available on this system, use the browser.
        import webbrowser

        print("CaptionKotha cholche:", URL)
        print("Bondho korte ei window bondho koro.")
        webbrowser.open(URL)
        threading.Event().wait()
