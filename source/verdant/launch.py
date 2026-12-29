import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)


def open_when_ready():
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8501/_stcore/health", timeout=1) as response:
                if response.status == 200:
                    chrome_paths = [Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe", Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe"]
                    chrome = next((p for p in chrome_paths if p.is_file()), None)
                    if chrome:
                        subprocess.Popen([str(chrome), "http://127.0.0.1:8501"])
                    else:
                        webbrowser.open("http://127.0.0.1:8501")
                    return
        except OSError:
            pass
        time.sleep(1)


if __name__ == "__main__":
    threading.Thread(target=open_when_ready, daemon=True).start()
    subprocess.run([sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), "--server.address=127.0.0.1", "--server.port=8501"], check=True)
