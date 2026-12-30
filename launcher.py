"""CaptionKotha desktop launcher.

Double-clicking the packaged app starts the local studio and opens it
in the default browser. A phone on the same Wi-Fi can open the printed
phone address and use the same studio from its browser.
"""
import os
import socket
import threading
import time
import webbrowser

import uvicorn

from backend.app import app

PORT = 8765
URL = f"http://127.0.0.1:{PORT}"


def lan_ip() -> str:
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


def open_browser() -> None:
    time.sleep(1.2)
    webbrowser.open(URL)


if __name__ == "__main__":
    host = os.environ.get("CAPTIONKOTHA_HOST", "0.0.0.0")
    print("CaptionKotha cholche:", URL)
    print(f"Phone theke use korte chaile eki Wi-Fi te theke browser-e kholo: http://{lan_ip()}:{PORT}")
    print("Bondho korte ei window bondho koro.")
    threading.Thread(target=open_browser, daemon=True).start()
    uvicorn.run(app, host=host, port=PORT, log_level="warning")
