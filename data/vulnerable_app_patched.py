from flask import Flask, request, jsonify
from werkzeug.utils import secure_filename
import sqlite3, os

app = Flask(__name__)
DB = "hospital.db"
UPLOAD_DIR = "uploads"
ALLOWED_EXT = {"jpg", "jpeg", "png", "pdf"}
os.makedirs(UPLOAD_DIR, exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB)
    conn.execute("CREATE TABLE IF NOT EXISTS patients (id INTEGER, name TEXT, diagnosis TEXT)")
    conn.execute("INSERT INTO patients VALUES (1, 'A. Rao', 'Hypertension')")
    conn.execute("INSERT INTO patients VALUES (2, 'B. Shah', 'Diabetes')")
    conn.commit()
    conn.close()

@app.route("/patient/search")
def search():
    patient_id = request.args.get("id", "")
    if not patient_id.isdigit():
        return jsonify({"error": "invalid id"}), 400
    conn = sqlite3.connect(DB)
    rows = conn.execute("SELECT * FROM patients WHERE id = ?", (patient_id,)).fetchall()
    return jsonify(rows)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT

@app.route("/upload", methods=["POST"])
def upload():
    f = request.files["file"]
    if not allowed_file(f.filename):
        return jsonify({"error": "file type not allowed"}), 400
    filename = secure_filename(f.filename)
    path = os.path.join(UPLOAD_DIR, filename)
    f.save(path)
    return jsonify({"saved": path})

if __name__ == "__main__":
    init_db()
    app.run(port=5000, debug=False)