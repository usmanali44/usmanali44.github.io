"""Start the Python web interface with a matching green theme."""
from pathlib import Path
import subprocess
import sys

def main():
    root=Path(__file__).resolve().parent
    command=[sys.executable,"-m","streamlit","run",str(root/"app.py"),
             "--server.address=127.0.0.1","--server.port=8501","--server.headless=true",
             "--browser.gatherUsageStats=false","--client.toolbarMode=minimal",
             "--theme.base=light","--theme.primaryColor=#245A40",
             "--theme.backgroundColor=#F5F7EF","--theme.secondaryBackgroundColor=#EAF1DD",
             "--theme.textColor=#23382D","--theme.baseRadius=large"]
    try:
        subprocess.run(command,cwd=root,check=True)
    except KeyboardInterrupt:
        pass
    except subprocess.CalledProcessError:
        print("Install the dependencies first: python -m pip install -r requirements.txt")
        sys.exit(1)

if __name__=="__main__":main()
