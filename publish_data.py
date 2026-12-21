# publish_data.py - sends the newest airwatch.db to GitHub, so the online dashboard updates
# Task Scheduler runs it every evening at 7:10 PM, after the prediction and the email.

import datetime
import os
import subprocess

FOLDER = os.path.dirname(os.path.abspath(__file__))
LOG_FILE = os.path.join(FOLDER, "publish.log")


def log(message):
    """Print a message and also add it to publish.log."""
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M}  {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def git(*args):
    """Run one git command inside the AirWatch folder."""
    return subprocess.run(["git", *args], cwd=FOLDER, capture_output=True, text=True)


git("add", "airwatch.db", "airwatch_model.joblib")
if git("diff", "--cached", "--quiet").returncode == 0:   # 0 means nothing changed
    log("No new data. Nothing to publish.")
else:
    git("commit", "-m", f"Update data {datetime.datetime.now():%Y-%m-%d %H:%M}")
    result = git("push")
    if result.returncode == 0:
        log("Published the newest data to GitHub.")
    else:
        log("ERROR: push failed: " + result.stderr.strip().replace("\n", " "))