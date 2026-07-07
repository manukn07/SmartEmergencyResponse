from flask import Flask, render_template, request, redirect, session, flash, jsonify
from datetime import timedelta
import mysql.connector

app = Flask(__name__)
app.secret_key = "smart_emergency_secret_key_2026"
app.permanent_session_lifetime = timedelta(days=1)

# DATABASE CONNECTION
db = mysql.connector.connect(
    host="127.0.0.1",
    user="root",
    password="",
    database="smart_emergency",
    port=3306
)

cursor = db.cursor(buffered=True)

# HOME
@app.route("/")
def home():
    return redirect("/login")


# REGISTER
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        gender = request.form["gender"]
        age = request.form["age"]
        phone = request.form["phone"]
        email = request.form["email"]
        password = request.form["password"]

        emergency_name = request.form["emergency_name"]
        emergency_phone = request.form["emergency_phone"]
        relationship = request.form["relationship"]

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        existing_user = cursor.fetchone()

        if existing_user:
            flash("Email already exists. Please use another email.", "error")
            return redirect("/register")

        cursor.execute("""
            INSERT INTO users
            (name, gender, age, phone, email, password, emergency_name, emergency_phone, relationship)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (name, gender, age, phone, email, password, emergency_name, emergency_phone, relationship))

        db.commit()

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO emergency_contacts
            (user_id, contact_name, contact_phone, relation)
            VALUES (%s,%s,%s,%s)
        """, (user_id, emergency_name, emergency_phone, relationship))

        db.commit()

        flash("Registration successful. Please login.", "success")
        return redirect("/login")

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip()
        password = request.form["password"].strip()

        session.permanent = True

        # ADMIN LOGIN
        if email == "admin@gmail.com" and password == "Admin@5120":
            session["admin"] = True
            session["admin_email"] = "admin@gmail.com"
            flash("Admin login successful.", "success")
            return redirect("/admin")

        cursor.execute(
            "SELECT * FROM users WHERE email=%s AND password=%s",
            (email, password)
        )
        user = cursor.fetchone()

        if user:
            session["user_id"] = user[0]
            session["user_name"] = user[1]
            flash("Login successful.", "success")
            return redirect("/dashboard")

        flash("Invalid email id or password.", "error")
        return redirect("/login")

    return render_template("login.html")


# DASHBOARD
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please login first.", "warning")
        return redirect("/login")

    cursor.execute("""
        SELECT id, contact_name, contact_phone, relation
        FROM emergency_contacts
        WHERE user_id=%s
        ORDER BY id ASC
    """, (session["user_id"],))

    contacts = cursor.fetchall()

    return render_template("dashboard.html", contacts=contacts)


# CREATE ALERT WHEN SOS CLICKED
@app.route("/create_alert", methods=["POST"])
def create_alert():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Please login first."})

    data = request.get_json()
    location = data.get("location") if data else ""

    cursor.execute("""
        INSERT INTO alerts (user_id, location, status)
        VALUES (%s, %s, %s)
    """, (session["user_id"], location, "active"))

    db.commit()

    return jsonify({
        "success": True,
        "message": "SOS sent. Active alert created successfully."
    })

# I'M SAFE - ACTIVE TO RESOLVED
@app.route("/safe", methods=["POST"])
def safe():
    if "user_id" not in session:
        return jsonify({"success": False, "message": "Please login first."})

    cursor.execute("""
        SELECT id FROM alerts
        WHERE user_id=%s AND LOWER(TRIM(status))='active'
        ORDER BY id DESC
        LIMIT 1
    """, (session["user_id"],))

    alert = cursor.fetchone()

    if alert:
        cursor.execute("""
            UPDATE alerts
            SET status='resolved'
            WHERE id=%s
        """, (alert[0],))
        db.commit()

        return jsonify({
            "success": True,
            "message": "You are safe now. Alert resolved successfully."
        })

    return jsonify({
        "success": True,
        "message": "You are safe. No active alert found."
    })

# ADD EMERGENCY CONTACT
@app.route("/add_contact", methods=["POST"])
def add_contact():
    if "user_id" not in session:
        flash("Please login first.", "warning")
        return redirect("/login")

    print(request.form)  # check received form data in terminal

    contact_name = (
        request.form.get("contact_name") or
        request.form.get("emergency_name") or
        request.form.get("name") or
        ""
    ).strip()

    contact_phone = (
        request.form.get("contact_phone") or
        request.form.get("emergency_phone") or
        request.form.get("phone") or
        request.form.get("number") or
        ""
    ).strip()

    relation = (
        request.form.get("relation") or
        request.form.get("relationship") or
        ""
    ).strip()

    if contact_name == "" or contact_phone == "" or relation == "":
        flash("Please fill all contact details.", "warning")
        return redirect("/dashboard")

    cursor.execute("""
        INSERT INTO emergency_contacts (user_id, contact_name, contact_phone, relation)
        VALUES (%s, %s, %s, %s)
    """, (
        session["user_id"],
        contact_name,
        contact_phone,
        relation
    ))

    db.commit()

    flash("Emergency contact added successfully.", "success")
    return redirect("/dashboard")

# DELETE CONTACT
@app.route("/delete_contact/<int:contact_id>", methods=["POST"])
def delete_contact(contact_id):
    if "user_id" not in session:
        return jsonify({
            "success": False,
            "message": "Please login first."
        })

    cursor.execute("""
        DELETE FROM emergency_contacts
        WHERE id=%s AND user_id=%s
    """, (contact_id, session["user_id"]))

    db.commit()

    return jsonify({
        "success": True,
        "message": "Emergency contact deleted successfully."
    })

# PROFILE
@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user_id" not in session:
        flash("Please login first.", "warning")
        return redirect("/login")

    if request.method == "POST":
        name = request.form["name"]
        gender = request.form["gender"]
        age = request.form["age"]
        phone = request.form["phone"]
        email = request.form["email"]

        contact_ids = request.form.getlist("contact_id[]")
        contact_names = request.form.getlist("contact_name[]")
        contact_phones = request.form.getlist("contact_phone[]")
        relations = request.form.getlist("relation[]")

        cursor.execute("""
            UPDATE users SET
            name=%s, gender=%s, age=%s, phone=%s, email=%s
            WHERE id=%s
        """, (name, gender, age, phone, email, session["user_id"]))

        for i in range(len(contact_names)):
            contact_id = contact_ids[i]
            contact_name = contact_names[i]
            contact_phone = contact_phones[i]
            relation = relations[i]

            if contact_name.strip() == "" or contact_phone.strip() == "" or relation.strip() == "":
                continue

            cursor.execute("""
                UPDATE emergency_contacts SET
                contact_name=%s, contact_phone=%s, relation=%s
                WHERE id=%s AND user_id=%s
            """, (contact_name, contact_phone, relation, contact_id, session["user_id"]))

        db.commit()

        flash("Profile and emergency contacts updated successfully.", "success")
        return redirect("/profile")

    cursor.execute("SELECT id, name, gender, age, phone, email FROM users WHERE id=%s", (session["user_id"],))
    user = cursor.fetchone()

    cursor.execute("""
        SELECT id, contact_name, contact_phone, relation
        FROM emergency_contacts
        WHERE user_id=%s
        ORDER BY id ASC
    """, (session["user_id"],))

    contacts = cursor.fetchall()

    return render_template("profile.html", user=user, contacts=contacts)
# SOS
@app.route("/sos", methods=["POST"])
def sos():
    if "user_id" not in session:
        return jsonify({"message": "Unauthorized"})

    data = request.get_json()
    location = data.get("location")
    incident = data.get("incident")

    cursor.execute("""
        INSERT INTO alerts (user_id, status, location, incident_type)
        VALUES (%s,%s,%s,%s)
    """, (session["user_id"], "ACTIVE", location, incident))

    db.commit()

    return jsonify({"message": "SOS alert saved successfully"})



# ADMIN
@app.route("/admin")
def admin():
    # STRONG ADMIN PROTECTION
    if session.get("admin") is not True or session.get("admin_email") != "admin@gmail.com":
        session.clear()
        flash("Access denied. Please login as admin.", "error")
        return redirect("/login")

    cursor.execute("SELECT COUNT(*) FROM users")
    total_users = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM alerts WHERE LOWER(TRIM(status))='active'")
    active_alerts = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM alerts WHERE LOWER(TRIM(status))='resolved'")
    resolved_alerts = cursor.fetchone()[0]

    cursor.execute("""
        SELECT id, name, gender, age, phone, email
        FROM users
        ORDER BY id DESC
    """)
    users = cursor.fetchall()

    cursor.execute("""
        SELECT alerts.id, users.name, users.phone, alerts.location, alerts.status, alerts.created_at
        FROM alerts
        JOIN users ON alerts.user_id = users.id
        ORDER BY alerts.id DESC
    """)
    alerts = cursor.fetchall()

    cursor.execute("""
        SELECT alerts.id, users.name, users.phone, alerts.location, alerts.status, alerts.created_at
        FROM alerts
        JOIN users ON alerts.user_id = users.id
        WHERE LOWER(TRIM(alerts.status))='active'
        ORDER BY alerts.id DESC
    """)
    active_alert_list = cursor.fetchall()

    cursor.execute("""
        SELECT alerts.id, users.name, users.phone, alerts.location, alerts.status, alerts.created_at
        FROM alerts
        JOIN users ON alerts.user_id = users.id
        WHERE LOWER(TRIM(alerts.status))='resolved'
        ORDER BY alerts.id DESC
    """)
    resolved_alert_list = cursor.fetchall()

    cursor.execute("""
        SELECT user_id, contact_name, contact_phone, relation
        FROM emergency_contacts
        ORDER BY id ASC
    """)
    contacts_data = cursor.fetchall()

    contacts_by_user = {}

    for contact in contacts_data:
        user_id = contact[0]

        if user_id not in contacts_by_user:
            contacts_by_user[user_id] = []

        contacts_by_user[user_id].append({
            "name": contact[1],
            "phone": contact[2],
            "relation": contact[3]
        })

    return render_template(
        "admin.html",
        total_users=total_users,
        active_alerts=active_alerts,
        resolved_alerts=resolved_alerts,
        users=users,
        alerts=alerts,
        active_alert_list=active_alert_list,
        resolved_alert_list=resolved_alert_list,
        contacts_by_user=contacts_by_user
    )


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    flash("Logout successful. Please login again.", "success")
    return redirect("/login")

if __name__ == "__main__":
    app.run(debug=True)