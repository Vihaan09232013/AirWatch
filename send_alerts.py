# send_alerts.py - emails tomorrow's air-quality prediction to everyone on the list.
# Task Scheduler runs this every evening at 7:05 PM, after predict_tomorrow.py.

import datetime
import smtplib
import sqlite3
from email.message import EmailMessage

from config import DATABASE_FILE
from email_settings import (SENDER_EMAIL, SENDER_NAME, TOWN, TEST_MODE, TEST_EMAIL,
                            PASSWORD_FILE, SUBSCRIBERS_FILE, ALERT_LOG_FILE)

# What to tell families for each kind of day
ADVICE = {
    "GOOD": "✅ Air should be clean. Fine for outdoor recess, sports practice and walking to school.",
    "MODERATE": "⚠️ Fine for most people. People who are very sensitive to air pollution "
                "should take it easy during long outdoor activities.",
    "SENSITIVE+": "🚨 Unhealthy for sensitive groups. People with asthma or heart or lung "
                  "problems, children and older adults should limit long or hard outdoor "
                  "activity. Consider indoor recess or practice.",
}


def log(message):
    """Print a message and also add it to alerts.log."""
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M}  {message}"
    print(line)
    with open(ALERT_LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_subscribers():
    """Read the email list. Skip empty lines and lines starting with #."""
    emails = []
    with open(SUBSCRIBERS_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line == "" or line.startswith("#"):
                continue
            if "@" not in line:
                log(f"Skipped a line that is not an email address (line: {line[:20]})")
                continue
            emails.append(line)
    return emails


def get_app_password():
    with open(PASSWORD_FILE) as f:
        return f.read().replace(" ", "").strip()   # Google shows it with spaces; remove them


def build_email(tomorrow, predicted, confidence, today_aqi):
    """Write the subject and the text of the email."""
    nice_date = datetime.date.fromisoformat(tomorrow).strftime("%A, %B %d")
    if today_aqi is None:
        today_aqi = "not available"
    subject = f"AirWatch: Tomorrow's air in {TOWN} is expected to be {predicted}"
    body = (
        f"Hello!\n\n"
        f"Tomorrow ({nice_date}) the air quality in {TOWN} is expected to be {predicted}.\n"
        f"The AirWatch AI is {confidence:.0%} sure.\n\n"
        f"{ADVICE[predicted]}\n\n"
        f"Today's highest air-quality index (AQI) was {today_aqi}.\n\n"
        f"For the latest official information, check AirNow.gov.\n\n"
        f"---\n"
        f"AirWatch is a student science project. The prediction is an estimate made by a "
        f"machine-learning model using U.S. EPA AirNow data (preliminary).\n"
        f"To stop these emails, reply with the word STOP.\n"
    )
    return subject, body


def main():
    today = datetime.date.today().isoformat()
    tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()

    con = sqlite3.connect(DATABASE_FILE)
    con.execute("""CREATE TABLE IF NOT EXISTS alerts_sent (
                       for_date TEXT PRIMARY KEY, sent_at TEXT, recipients INTEGER)""")

    # ---------- Step 1: find tomorrow's prediction ----------
    row = con.execute("SELECT predicted_class, confidence FROM predictions WHERE for_date = ?",
                      (tomorrow,)).fetchone()
    if row is None:
        log(f"No prediction for {tomorrow} yet. Run predict_tomorrow.py first.")
        return
    predicted, confidence = row

    today_aqi = con.execute("SELECT MAX(aqi) FROM readings WHERE date_observed = ?",
                            (today,)).fetchone()[0]

    # ---------- Step 2: only send once per day (real mode) ----------
    if not TEST_MODE:
        done = con.execute("SELECT COUNT(*) FROM alerts_sent WHERE for_date = ?", (tomorrow,)).fetchone()[0]
        if done > 0:
            log(f"Alerts for {tomorrow} were already sent. Nothing to do.")
            return

    # ---------- Step 3: who gets the email? ----------
    recipients = [TEST_EMAIL] if TEST_MODE else read_subscribers()
    if len(recipients) == 0:
        log("The subscriber list is empty. Nobody to email.")
        return

    # ---------- Step 4: write and send the emails ----------
    subject, body = build_email(tomorrow, predicted, confidence, today_aqi)
    sent = 0
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
        server.login(SENDER_EMAIL, get_app_password())
        for address in recipients:
            msg = EmailMessage()
            msg["From"] = f"{SENDER_NAME} <{SENDER_EMAIL}>"
            msg["To"] = address               # one email each, so nobody sees the other addresses
            msg["Subject"] = subject
            msg.set_content(body)
            server.send_message(msg)
            sent += 1

    # ---------- Step 5: remember and log ----------
    if TEST_MODE:
        log(f"TEST email for {tomorrow} ({predicted}) sent to the test address only.")
    else:
        con.execute("INSERT INTO alerts_sent VALUES (?, ?, ?)",
                    (tomorrow, datetime.datetime.now().isoformat(timespec="seconds"), sent))
        con.commit()
        log(f"Alerts for {tomorrow} ({predicted}) sent to {sent} people.")
    con.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"ERROR: {e}")