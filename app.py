import os
import csv
import requests
from datetime import datetime
from flask import Flask, render_template, Response, redirect, request, session, jsonify
from dotenv import load_dotenv
from camera_worker import CameraWorker, camera_frames

# ================= LOAD ENV =================

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

# ================= APP =================

app = Flask(__name__)
app.secret_key = "super_secret_key"

# ================= USERS =================

USERS = {
    "authority": {"password": "admin123", "role": "authority"},
    "user": {"password": "1234", "role": "user"}
}

# ================= CAMERA =================

camera_sources = {"CAM1": 1}
workers = []

for cam_id, source in camera_sources.items():
    worker = CameraWorker(cam_id, source)
    worker.start()
    workers.append(worker)

# ================= LOG FILE =================

LOG_FILE = "alerts_log.csv"

if not os.path.exists(LOG_FILE):
    with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Time", "Camera", "Message"])

# ================= TELEGRAM =================

def send_telegram(message):
    if not BOT_TOKEN or not CHAT_ID:
        print("Telegram not configured")
        return
    try:
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {"chat_id": CHAT_ID, "text": message}
        r = requests.post(url, data=payload, timeout=5)
        print("Telegram:", r.text)
    except Exception as e:
        print("Telegram error:", e)

# ================= LOGIN =================

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        if username in USERS and USERS[username]["password"] == password:
            session["role"] = USERS[username]["role"]
            return redirect("/authority" if session["role"] == "authority" else "/user")

    return render_template("login.html")

# ================= DASHBOARDS =================

@app.route("/authority")
def authority_dashboard():
    if session.get("role") != "authority":
        return redirect("/")
    return render_template("dashboard.html")

@app.route("/user")
def user_dashboard():
    if session.get("role") != "user":
        return redirect("/")
    return render_template("user_dashboard.html")

# ================= MANUAL ALERT =================

@app.route("/manual_alert", methods=["POST"])
def manual_alert():
    if session.get("role") != "authority":
        return jsonify({"status": "unauthorized"}), 403

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    message = "MANUAL ALERT TRIGGERED - HIGH RISK"

    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, "CAM1", message])

    send_telegram(f"PRISM SAFE ALERT\nTime: {timestamp}\nCamera: CAM1\nStatus: MANUAL ALERT")

    return jsonify({"status": "success"})

# ================= ALERTS PAGE =================

@app.route("/alerts")
def alerts_page():
    if session.get("role") != "authority":
        return redirect("/")
    return render_template("alerts.html")

# ================= LOGS PAGE =================

@app.route("/logs")
def logs_page():
    if session.get("role") != "authority":
        return redirect("/")
    return render_template("logs.html")

# ================= SETTINGS =================

@app.route("/settings", methods=["GET", "POST"])
def settings_page():
    if session.get("role") != "authority":
        return redirect("/")
    return render_template("settings.html")

# ================= API ROUTES =================

@app.route("/api/alerts")
def api_alerts():
    data = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return jsonify(data[::-1])

@app.route("/api/logs")
def api_logs():
    data = []
    with open(LOG_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return jsonify(data[::-1])

# ================= VIDEO =================

def generate(camera_id):
    while True:
        if camera_id in camera_frames:
            frame = camera_frames[camera_id]
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@app.route("/video/<camera_id>")
def video(camera_id):
    return Response(generate(camera_id),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# ================= LOGOUT =================

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= RUN =================

if __name__ == "__main__":
    app.run(debug=False)
