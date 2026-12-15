from flask import Flask, request, jsonify
import sqlite3, os

app = Flask(__name__)
DB = "hospital.db"
UPLOAD_DIR = "uploads"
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
    conn = sqlite3.connect(DB)
    query = f"SELECT * FROM patients WHERE id = {patient_id}"
    try:
        rows = conn.execute(query).fetchall()
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    return jsonify(rows)

@app.route("/upload", methods=["POST"])
def upload():
    f = request.files["file"]
    path = os.path.join(UPLOAD_DIR, f.filename)
    f.save(path)
    return jsonify({"saved": path})

if __name__ == "__main__":
    init_db()
    app.run(port=5000, debug=True)