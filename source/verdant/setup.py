import subprocess
import sys
import shutil
from pathlib import Path

root = Path(__file__).resolve().parent
if sys.version_info[:2] not in {(3, 11), (3, 12)}:
    uv = shutil.which("uv")
    if uv:
        print("Preparing compatible Python 3.12 using uv. Internet is required.")
        raise SystemExit(subprocess.call([uv, "run", "--no-project", "--python", "3.12", str(root / "setup.py")]))
    raise SystemExit("Please install Python 3.12, then run: py -3.12 setup.py")
environment = root / ".venv"
subprocess.run([sys.executable, "-m", "venv", str(environment)], check=True)
python = environment / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
subprocess.run([str(python), "-m", "pip", "install", "-r", str(root / "requirements.txt")], check=True)
print("Setup finished. Starting Verdant.")
subprocess.run([str(python), str(root / "launch.py")], check=True)
