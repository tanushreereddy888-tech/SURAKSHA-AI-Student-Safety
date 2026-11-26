import os

import re
from google import genai
from dotenv import load_dotenv



from flask import (
    Flask, request, redirect, url_for, flash,
    render_template, render_template_string, get_flashed_messages, abort, jsonify
)

from flask_sqlalchemy import SQLAlchemy

from sqlalchemy import text, inspect

from flask_login import (

    LoginManager, UserMixin, login_user,

    login_required, logout_user, current_user

)

from werkzeug.security import generate_password_hash, check_password_hash

from markupsafe import escape

from datetime import datetime
load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
print("Gemini API key loaded:", bool(GEMINI_API_KEY))





# ==================================================

# 1. APPLICATION CONFIGURATION

# ==================================================



app = Flask(__name__)



app.config["SECRET_KEY"] = os.environ.get(

    "SURAKSHA_SECRET_KEY", "dev-key-change-before-deployment"

)

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///suraksha.db"

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False



db = SQLAlchemy(app)



login_manager = LoginManager()

login_manager.init_app(app)

login_manager.login_view = "student_login"





# ==================================================

# 2. DATABASE MODELS

# ==================================================



class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(120), nullable=False)

    username = db.Column(db.String(254), unique=True, nullable=False)

    password_hash = db.Column(db.String(256), nullable=False)

    role = db.Column(db.String(20), nullable=False, default="student")





class RoadReport(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(

        db.Integer, db.ForeignKey("user.id"), nullable=False

    )

    hazard_type = db.Column(db.String(60), nullable=False)

    location = db.Column(db.String(250), nullable=False)

    description = db.Column(db.Text, nullable=False)
    severity = db.Column(db.String(20), nullable=False, default="Medium")
    latitude = db.Column(db.Float, nullable=True)
    longitude = db.Column(db.Float, nullable=True)

    status = db.Column(db.String(30), nullable=False, default="Pending")

    created_at = db.Column(db.DateTime, default=datetime.utcnow)



    student = db.relationship("User", backref="road_reports")
   
class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.Integer, db.ForeignKey("user.id"), nullable=False
    )

    message = db.Column(db.Text, nullable=False)

    sender = db.Column(db.String(20), nullable=False)

    created_at = db.Column(
        db.DateTime, default=datetime.utcnow
    )

    student = db.relationship("User", backref="chat_messages")


@login_manager.user_loader

def load_user(user_id):

    return db.session.get(User, int(user_id))





# ==================================================

# 3. VALIDATION

# ==================================================



def valid_email(email):

    if not email or len(email) > 254:

        return False



    pattern = (

        r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"

        r"[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+$"

    )



    return bool(

        re.fullmatch(pattern, email)

        and ".." not in email

    )





# ==================================================

# 4. WEBSITE DESIGN

# ==================================================



STYLE = """

<style>

* { box-sizing: border-box; }
.severity-badge {
    padding: 5px 12px;
    border-radius: 20px;
    font-weight: bold;
    display: inline-block;
}

.severity-high {
    background-color: #ffcccc;
    color: #cc0000;
}

.severity-medium {
    background-color: #ffe0b2;
    color: #e65100;
}

.severity-low {
    background-color: #c8e6c9;
    color: #1b5e20;
}



body {

    margin: 0;

    font-family: Arial, sans-serif;

    background: #f1f5f9;

    color: #1e293b;

}



header {

    background: #0f172a;

    color: white;

    padding: 22px;

    text-align: center;

}



header h1 { margin: 0; font-size: 28px; }

header p { color: #cbd5e1; }



nav {

    background: white;

    padding: 15px;

    text-align: center;

    border-bottom: 1px solid #e2e8f0;

}



nav a {

    color: #0f766e;

    text-decoration: none;

    margin: 7px 10px;

    font-weight: bold;

    display: inline-block;

}



.container {

    max-width: 1100px;

    margin: 30px auto;

    padding: 25px;

    background: white;

    border-radius: 12px;

    box-shadow: 0 4px 18px rgba(0,0,0,0.07);

}



h2 { color: #0f766e; }



input, select, textarea {

    display: block;

    width: 100%;

    padding: 12px;

    margin: 8px 0 18px;

    border: 1px solid #cbd5e1;

    border-radius: 6px;

    font-size: 15px;

}



textarea {

    min-height: 120px;

    resize: vertical;

}



label { font-weight: bold; }



button, .button {

    background: #0f766e;

    color: white;

    border: none;

    padding: 11px 16px;

    border-radius: 6px;

    cursor: pointer;

    text-decoration: none;

    display: inline-block;

    font-size: 14px;

}



button:hover, .button:hover { background: #115e59; }



.card {

    padding: 20px;

    background: #f8fafc;

    border: 1px solid #e2e8f0;

    border-radius: 10px;

    margin: 15px 0;

}



.cards {

    display: grid;

    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));

    gap: 15px;

}



.message {

    padding: 12px;

    margin: 10px 0;

    border-radius: 6px;

    background: #ecfdf5;

    color: #065f46;

}



.error {

    background: #fef2f2;

    color: #991b1b;

}



table {

    width: 100%;

    border-collapse: collapse;

    margin: 18px 0;

}



th, td {

    border: 1px solid #e2e8f0;

    padding: 10px;

    text-align: left;

    overflow-wrap: anywhere;

}



th { background: #0f172a; color: white; }

tr:nth-child(even) { background: #f8fafc; }



.small { font-size: 13px; color: #64748b; }



footer {

    text-align: center;

    padding: 25px;

    color: #64748b;

}



.inline-form { margin: 0; }

.inline-form select { margin: 0 0 8px; }



@media (max-width: 650px) {

    .container { margin: 12px; padding: 15px; }

    table { font-size: 12px; }

    th, td { padding: 6px; }

}

</style>

"""





BASE_PAGE = """

<!DOCTYPE html>

<html lang="en">

<head>

    <meta charset="UTF-8">

    <meta name="viewport" content="width=device-width, initial-scale=1.0">

    <title>{{ page_title }} - SURAKSHA AI</title>

    {{ style|safe }}

</head>

<body>



<header>

    <h1>🛡️ SURAKSHA AI</h1>

    <p>Student Safety &amp; Wellbeing</p>

</header>



<nav>

    <a href="{{ url_for('home') }}">Home</a>



    {% if current_user.is_authenticated %}

        <a href="{{ url_for('dashboard') }}">Dashboard</a>
        <a href="{{ url_for('hazard_map') }}">Hazard Map</a>



        {% if current_user.role == 'student' %}

            <a href="{{ url_for('road_report') }}">Report Road Hazard</a>

            <a href="{{ url_for('my_reports') }}">My Reports</a>

        {% endif %}



        <a href="{{ url_for('logout') }}">Logout</a>

    {% else %}

        <a href="{{ url_for('student_login') }}">Student Login</a>

        <a href="{{ url_for('register') }}">Register</a>

        <a href="{{ url_for('admin_portal') }}">Admin Login</a>

    {% endif %}

</nav>



<div class="container">

    {% for category, message in get_flashed_messages(with_categories=true) %}

        <div class="{{ 'message error' if category == 'error' else 'message' }}">

            {{ message }}

        </div>

    {% endfor %}



    {{ content|safe }}

</div>



<footer>SURAKSHA AI | MCA Major Project</footer>



</body>

</html>

"""





def render_page(title, content):

    return render_template_string(

        BASE_PAGE,

        page_title=title,

        style=STYLE,

        content=content

    )





# ==================================================

# 5. HOME PAGE

# ==================================================



@app.route("/")

def home():

    content = """

    <h2>Your Safety Matters</h2>



    <p>

        SURAKSHA AI promotes road safety, student wellbeing

        and preventive support through technology.

    </p>



    <div class="cards">

        <div class="card">

            <h3>🚦 Road Safety</h3>

            <p>Report potholes, damaged roads and other road hazards.</p>

        </div>



        <div class="card">

            <h3>💚 Wellbeing</h3>

            <p>Wellbeing resources will be added in a future step.</p>

        </div>



        <div class="card">

            <h3>🤖 AI Support</h3>

            <p>AI-based safety demonstrations will be developed.</p>

        </div>

    </div>



    <br>

    <a class="button" href="/student-login">Student Login</a>

    <a class="button" href="/register">Create Student Account</a>

    """



    return render_page("Home", content)





# ==================================================

# 6. STUDENT REGISTRATION

# ==================================================



@app.route("/register", methods=["GET", "POST"])

def register():

    if current_user.is_authenticated:

        return redirect(url_for("dashboard"))



    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()

        email = request.form.get("email", "").strip().lower()

        password = request.form.get("password", "")

        confirm_password = request.form.get("confirm_password", "")



        if not full_name or not email or not password or not confirm_password:

            flash("Please fill in all fields.", "error")



        elif len(full_name) > 120:

            flash("Full name must be 120 characters or fewer.", "error")



        elif not valid_email(email):

            flash("Enter a valid email address.", "error")



        elif len(password) < 8:

            flash("Password must contain at least 8 characters.", "error")



        elif len(password) > 128:

            flash("Password must be 128 characters or fewer.", "error")



        elif password != confirm_password:

            flash("Passwords do not match.", "error")



        elif User.query.filter_by(username=email).first():

            flash("This email is already registered. Please log in.", "error")



        else:

            student = User(

                full_name=full_name,

                username=email,

                password_hash=generate_password_hash(password),

                role="student"

            )



            db.session.add(student)

            db.session.commit()



            login_user(student)

            flash("Your student account was created successfully.")

            return redirect(url_for("dashboard"))



    content = """

    <h2>Student Registration</h2>



    <form method="POST">

        <label>Full Name</label>

        <input type="text" name="full_name" maxlength="120"

               autocomplete="name" required>



        <label>Email Address</label>

        <input type="email" name="email" maxlength="254"

               placeholder="student@gmail.com"

               autocomplete="email" required>



        <label>Password</label>

        <input type="password" name="password" minlength="8"

               maxlength="128" autocomplete="new-password" required>



        <label>Confirm Password</label>

        <input type="password" name="confirm_password" minlength="8"

               maxlength="128" autocomplete="new-password" required>



        <p class="small">Password must contain at least 8 characters.</p>

        <button type="submit">Create Account</button>

    </form>



    <p>Already registered? <a href="/student-login">Log in here</a>.</p>

    """



    return render_page("Student Registration", content)





# ==================================================

# 7. STUDENT LOGIN

# ==================================================



@app.route("/student-login", methods=["GET", "POST"])

def student_login():

    if current_user.is_authenticated:

        return redirect(url_for("dashboard"))



    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()

        password = request.form.get("password", "")



        student = User.query.filter_by(

            username=email,

            role="student"

        ).first()



        if student and check_password_hash(student.password_hash, password):

            login_user(student)

            flash("Login successful.")

            return redirect(url_for("dashboard"))



        flash("Incorrect email or password.", "error")



    content = """

    <h2>Student Login</h2>



    <form method="POST">

        <label>Registered Email Address</label>

        <input type="email" name="email" autocomplete="email" required>



        <label>Password</label>

        <input type="password" name="password"

               autocomplete="current-password" required>



        <button type="submit">Login</button>

    </form>



    <p>New student? <a href="/register">Create an account</a>.</p>

    """



    return render_page("Student Login", content)





# ==================================================

# 8. ADMIN LOGIN

# ==================================================



@app.route("/admin", methods=["GET", "POST"])

def admin_portal():

    if current_user.is_authenticated:

        if current_user.role == "admin":

            return redirect(url_for("dashboard"))



        logout_user()

        flash("Your student session has ended. Please log in as admin.")



    if request.method == "POST":

        username = request.form.get("username", "").strip().lower()

        password = request.form.get("password", "")



        admin = User.query.filter_by(

            username=username,

            role="admin"

        ).first()



        if admin and check_password_hash(admin.password_hash, password):

            login_user(admin)

            flash("Admin login successful.")

            return redirect(url_for("dashboard"))



        flash("Invalid admin username or password.", "error")



    content = """

    <h2>Admin Login</h2>



    <form method="POST">

        <label>Admin Username</label>

        <input type="text" name="username" autocomplete="username" required>



        <label>Admin Password</label>

        <input type="password" name="password"

               autocomplete="current-password" required>



        <button type="submit">Admin Login</button>

    </form>

    """



    return render_page("Admin Login", content)





# ==================================================

# 9. STUDENT ROAD HAZARD REPORTING

# ==================================================



@app.route("/road-report", methods=["GET", "POST"])

@login_required

def road_report():

    if current_user.role != "student":

        abort(403)



    if request.method == "POST":

        hazard_type = request.form.get("hazard_type", "").strip()

        severity = request.form.get("severity", "").strip()

        location = request.form.get("location", "").strip()

        description = request.form.get("description", "").strip()



        latitude = request.form.get("latitude", "").strip()

        longitude = request.form.get("longitude", "").strip()



        allowed_types = [

            "Pothole",

            "Damaged Road",

            "Broken Streetlight",

            "Waterlogging",

            "Other"

        ]



        if hazard_type not in allowed_types:

            flash("Please select a valid hazard type.", "error")

        elif severity not in ["High", "Medium", "Low"]:

            flash("Please select a valid hazard severity.", "error")



        elif not location or len(location) > 250:

            flash("Enter a location of up to 250 characters.", "error")



        elif not description or len(description) > 3000:

            flash("Enter a description of up to 3000 characters.", "error")



        else:

            try:

                lat = float(latitude) if latitude else None

                lon = float(longitude) if longitude else None



                if lat is not None and not -90 <= lat <= 90:

                    raise ValueError()



                if lon is not None and not -180 <= lon <= 180:

                    raise ValueError()



            except ValueError:

                flash("Invalid GPS coordinates.", "error")

                return redirect(url_for("road_report"))



            report = RoadReport(

                student_id=current_user.id,

                hazard_type=hazard_type,

                location=location,

                description=description,

                severity=severity,

                latitude=lat,

                longitude=lon,

                status="Pending"

            )



            db.session.add(report)

            db.session.commit()



            flash("Your road safety report was submitted successfully.")

            return redirect(url_for("my_reports"))



    
    content = """

    <h2>🚦 Report a Road Hazard</h2>



    <p>

        Report potholes, damaged roads, broken streetlights

        and other hazards to support safer roads.

    </p>



    <form method="POST">

        <label>Hazard Type</label>

        <select name="hazard_type" required>

            <option value="">Select hazard type</option>

            <option value="Pothole">Pothole</option>

            <option value="Damaged Road">Damaged Road</option>

            <option value="Broken Streetlight">Broken Streetlight</option>

            <option value="Waterlogging">Waterlogging</option>

            <option value="Other">Other</option>

                </select>

        <label>Hazard Severity</label>

        <select name="severity" required>

            <option value="">Select severity</option>

            <option value="High">High - Dangerous</option>

            <option value="Medium">Medium - Moderate</option>

            <option value="Low">Low - Minor</option>

        </select>

        <label>Location</label>

        <input type="text" name="location" maxlength="250"

               placeholder="Enter street, area or landmark" required>



        <label>Description</label>

        <textarea name="description" maxlength="3000"

                  placeholder="Describe the hazard and any safety concerns"

                  required></textarea>



        <input type="hidden" name="latitude" id="latitude">

        <input type="hidden" name="longitude" id="longitude">



        <button type="button" onclick="getGPSLocation()">

            📍 Get My GPS Location

        </button>



        <p id="gps_status"></p>



        <button type="submit">Submit Road Report</button>

    </form>



    <script>

    function getGPSLocation() {

        const status = document.getElementById("gps_status");



        if (!navigator.geolocation) {

            status.innerText = "GPS is not supported by this browser.";

            return;

        }



        status.innerText = "Getting your location...";



        navigator.geolocation.getCurrentPosition(

            function(position) {

                document.getElementById("latitude").value =

                    position.coords.latitude;



                document.getElementById("longitude").value =

                    position.coords.longitude;



                status.innerText = "GPS location captured successfully!";

            },

            function(error) {

                status.innerText =

                    "Unable to get location. Please allow location access.";

            }

        );

    }

    </script>

    """



    return render_page("Report Road Hazard", content)



# ==================================================

# 10. STUDENT'S OWN REPORTS

# ==================================================



@app.route("/my-reports")

@login_required

def my_reports():

    if current_user.role != "student":

        abort(403)



    reports = RoadReport.query.filter_by(

        student_id=current_user.id

    ).order_by(RoadReport.created_at.desc()).all()



    rows = ""



    for report in reports:

        rows += f"""

        <tr>

            <td>{report.id}</td>

            <td>{escape(report.hazard_type)}</td>

            <td>{escape(report.location)}</td>

            <td>{escape(report.description)}</td>

            <td>{escape(report.severity)}</td>

            <td>{escape(report.status)}</td>

            <td>{report.created_at.strftime('%d-%m-%Y %H:%M')}</td>

        </tr>

        """



    if not rows:

        rows = """

        <tr>

            <td colspan="6">You have not submitted any road reports yet.</td>

        </tr>

        """



    content = f"""

    <h2>My Road Safety Reports</h2>



    <p>View the reports you have submitted and their current status.</p>



    <a class="button" href="/road-report">Submit New Report</a>



    <table>

        <thead>

            <tr>

                <th>ID</th>

                <th>Hazard</th>

                <th>Location</th>

                <th>Description</th>

                <th>Severity</th>

                <th>GPS Location</th>

                <th>Status</th>

                <th>Date</th>

            </tr>

        </thead>

        <tbody>{rows}</tbody>

    </table>

    """



    return render_page("My Road Reports", content)





# ==================================================

# 11. ADMIN DASHBOARD AND STUDENT MANAGEMENT

# ==================================================


@app.route("/dashboard")
@login_required
def dashboard():

    if current_user.role == "admin":

        students = User.query.filter_by(
            role="student"
        ).order_by(User.id.desc()).all()

        reports = RoadReport.query.order_by(
            RoadReport.created_at.desc()
        ).all()

        student_rows = ""

        for student in students:
            student_rows += f"""
            <tr>
                <td>{student.id}</td>
                <td>{escape(student.full_name)}</td>
                <td>{escape(student.username)}</td>
            </tr>
            """

        if not student_rows:
            student_rows = """
            <tr><td colspan="3">No students registered yet.</td></tr>
            """

        report_rows = ""

        for report in reports:

            student_name = (
                report.student.full_name
                if report.student else "Unknown"
            )

            if report.latitude is not None and report.longitude is not None:
                gps_display = f'''
                <a href="https://www.google.com/maps?q={report.latitude},{report.longitude}"
                   target="_blank" rel="noopener noreferrer">
                   📍 View on Map
                </a>
                '''
            else:
                gps_display = "Not available"

            report_rows += f"""
            <tr>
                <td>{report.id}</td>
                <td>{escape(student_name)}</td>
                <td>{escape(report.hazard_type)}</td>
                <td>{escape(report.location)}</td>
                <td>{escape(report.description)}</td>
                <td>
                  <span class="severity-badge severity-{escape(report.severity.lower())}">
                   {escape(report.severity)}
                  </span>
                </td>
                <td>{gps_display}</td>
                <td>{escape(report.status)}</td>
                <td>{report.created_at.strftime('%d-%m-%Y %H:%M')}</td>
                <td>
                    <form class="inline-form"
                          method="POST"
                          action="/admin/report/{report.id}/status">

                        <select name="status" required>
                            <option value="Pending"
                                {"selected" if report.status == "Pending" else ""}>
                                Pending
                            </option>

                            <option value="In Progress"
                                {"selected" if report.status == "In Progress" else ""}>
                                In Progress
                            </option>

                            <option value="Resolved"
                                {"selected" if report.status == "Resolved" else ""}>
                                Resolved
                            </option>
                        </select>

                        <button type="submit">Update</button>
                    </form>
                </td>
            </tr>
            """

        if not report_rows:
            report_rows = """
            <tr><td colspan="9">No road safety reports submitted yet.</td></tr>
            """

        content = f"""
        <h2>Welcome, SURAKSHA Administrator!</h2>

        <p>You are signed in as: <strong>admin</strong></p>

        <div class="cards">
            <div class="card">
                <h3>Student Management</h3>
                <h2>{len(students)}</h2>
                <p>Total registered students</p>
            </div>

            <div class="card">
                <h3>Road Safety Reports</h3>
                <h2>{len(reports)}</h2>
                <p>Total submitted reports</p>
            </div>

            <div class="card">
                <h3>Pending Reports</h3>
                <h2>{sum(1 for r in reports if r.status == "Pending")}</h2>
                <p>Reports awaiting action</p>
            </div>
        </div>

        <h2>Registered Students</h2>

        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Full Name</th>
                    <th>Email Address</th>
                </tr>
            </thead>
            <tbody>{student_rows}</tbody>
        </table>

        <h2>Road Safety Report Management</h2>

        <p>Review reports and update their status below.</p>

        <table>
            <thead>
                <tr>
                    <th>ID</th>
                    <th>Student</th>
                    <th>Hazard</th>
                    <th>Location</th>
                    <th>Description</th>
                    <th>Severity</th>
                    <th>GPS Location</th>
                    <th>Status</th>
                    <th>Date</th>
                    <th>Update Status</th>
                </tr>
            </thead>
            <tbody>{report_rows}</tbody>
        </table>
        """

        return render_page("Admin Dashboard", content)

    content = f"""
    <h2>Welcome, {escape(current_user.full_name)}!</h2>

    <p>You are signed in as: <strong>student</strong></p>

    <div class="cards">
        <div class="card">
            <h3>🚦 Road Safety</h3>
            <p>Report a pothole, damaged road or other hazard.</p>
            <a class="button" href="/road-report">Report a Hazard</a>
        </div>

        <div class="card">
            <h3>📋 My Reports</h3>
            <p>View the reports you have submitted.</p>
            <a class="button" href="/my-reports">View My Reports</a>
        </div>


        <div class="card">
            <h3>🤖 Student Support Chatbot</h3>
            <p>Get instant answers to your road safety questions.</p>
            <a class="button" href="/student-chatbot">Chat Now</a>
        </div>

        <div class="card">
            <h3>📜 Chat History</h3>
            <p>View your previous chatbot conversations.</p>
            <a class="button" href="/chat-history">View Chat History</a>
        </div>

        <div class="card">
            <h3>👤 Account Details</h3>
            <p><strong>Name:</strong> {escape(current_user.full_name)}</p>
            <p><strong>Email:</strong> {escape(current_user.username)}</p>
        </div>

                <div class="card">
            <h3>💚 Wellbeing Resources</h3>
            <p>Access helpful tips for mental health, stress management and healthy habits.</p>
            <a class="button" href="/wellbeing">Explore Resources</a>
        </div>
    </div>
    """

    return render_page("Student Dashboard", content)

# ==================================================

# 12. ADMIN REPORT STATUS UPDATE

# ==================================================

# ==================================================
# HAZARD MAP
# ==================================================

@app.route("/hazard-map")
@login_required
def hazard_map():

    content = """
    <h2>🗺️ Interactive Road Hazard Map</h2>

    <p>View road hazards reported by students across different locations.</p>

    <div id="hazard-map"
         style="height: 500px; width: 100%; border-radius: 10px;">
    </div>

    <p id="map-message">Loading reported hazards...</p>

    <link rel="stylesheet"
          href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">

    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

    <script>
    const map = L.map('hazard-map').setView([12.9716, 77.5946], 11);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors'
    }).addTo(map);

    fetch('/api/hazards')
        .then(response => response.json())
        .then(data => {

            let count = 0;

            data.forEach(hazard => {

                if (hazard.latitude !== null &&
                    hazard.longitude !== null) {

                    const marker = L.marker([
                        hazard.latitude,
                        hazard.longitude
                    ]).addTo(map);

                    const popup = document.createElement('div');

                    const title = document.createElement('strong');
                    title.textContent = hazard.hazard_type;

                    const location = document.createElement('p');
                    location.textContent = 'Location: ' + hazard.location;

                    const description = document.createElement('p');
                    description.textContent = hazard.description;

                    const severity = document.createElement('p');
                    severity.textContent = 'Severity: ' + hazard.severity;

                    const status = document.createElement('p');
                    status.textContent = 'Status: ' + hazard.status;

                    popup.append(title, location, description, severity, status);

                    marker.bindPopup(popup);

                    count++;
                }
            });

            document.getElementById('map-message').textContent =
                count + ' road hazards displayed on the map.';

        })
        .catch(error => {
            document.getElementById('map-message').textContent =
                'Unable to load road hazards.';
            console.error(error);
        });
    </script>
    """

    return render_page("Hazard Map", content)


@app.route("/api/hazards")
@login_required
def hazard_data():

    reports = RoadReport.query.all()

    hazards = []

    for report in reports:

        hazards.append({
            "id": report.id,
            "hazard_type": report.hazard_type,
            "location": report.location,
            "description": report.description,
            "severity": report.severity,
            "status": report.status,
            "latitude": report.latitude,
            "longitude": report.longitude
        })

    return jsonify(hazards)

@app.route("/admin/report/<int:report_id>/status", methods=["POST"])

@login_required

def update_report_status(report_id):

    if current_user.role != "admin":

        abort(403)



    report = db.session.get(RoadReport, report_id)



    if report is None:

        abort(404)



    new_status = request.form.get("status", "").strip()



    allowed_statuses = ["Pending", "In Progress", "Resolved"]



    if new_status not in allowed_statuses:

        flash("Invalid report status.", "error")

    else:

        report.status = new_status

        db.session.commit()

        flash(f"Report #{report.id} status updated to {new_status}.")



    return redirect(url_for("dashboard"))





# ==================================================

# 13. LOGOUT

# ==================================================




@app.route("/wellbeing")
@login_required
def wellbeing():

    if current_user.role != "student":
        return redirect(url_for("dashboard"))

    return render_template("wellbeing.html")


@app.route("/student-chatbot")
@login_required
def student_chatbot():

    if current_user.role != "student":
        return redirect(url_for("dashboard"))

    return render_template("chatbot.html")


@app.route("/api/save-chat", methods=["POST"])
@login_required
def save_chat():
    if current_user.role != "student":
        return {"error": "Unauthorized"}, 403

    data = request.get_json(silent=True) or {}

    message = str(data.get("message", "")).strip()
    sender = data.get("sender")

    if not message or sender not in ["user", "bot"]:
        return {"error": "Invalid message"}, 400

    chat = ChatMessage(
        student_id=current_user.id,
        message=message,
        sender=sender
    )

    db.session.add(chat)
    db.session.commit()

    return {"success": True}, 200



@app.route("/api/chat", methods=["POST"])
@login_required
def gemini_chat():
    if current_user.role != "student":
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json(silent=True) or {}
    question = str(data.get("message", "")).strip()

    if not question:
        return jsonify({"error": "Please enter a message."}), 400

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        import time

        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model="gemini-3.8-flash",
                    contents=(
                        "You are SURAKSHA AI, a helpful student safety "
                        "and wellbeing assistant. Answer clearly and simply.\n\n"
                        + question
                    )
                )
                break

            except Exception as e:
                if "503" in str(e) and attempt < 2:
                    time.sleep(2)
                else:
                    raise

        answer = response.text or "Sorry, I could not generate a response."
        return jsonify({"answer": answer})

    except Exception as e:
        print("Gemini API Error:", str(e))
        return jsonify({
            "error": "The AI service is temporarily unavailable. Please try again."
        }), 500

     
@app.route("/chat-history")

@login_required
def chat_history():
    if current_user.role != "student":
        return redirect(url_for("dashboard"))

    return render_template("chat_history.html")


@app.route("/api/chat-history")
@login_required
def get_chat_history():
    if current_user.role != "student":
        return {"error": "Unauthorized"}, 403

    messages = ChatMessage.query.filter_by(
        student_id=current_user.id
    ).order_by(ChatMessage.created_at.asc()).all()

    return {
        "messages": [
            {
                "message": item.message,
                "sender": item.sender,
                "created_at": item.created_at.isoformat()
                if item.created_at else None
            }
            for item in messages
        ]
    }


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("home"))




# ==================================================

# 14. DATABASE SETUP

# ==================================================



with app.app_context():

    db.create_all()
    columns = inspect(db.engine).get_columns("road_report")

    column_names = [column["name"] for column in columns]

    if "severity" not in column_names:

        db.session.execute(text(
            "ALTER TABLE road_report "
            "ADD COLUMN severity VARCHAR(20) NOT NULL DEFAULT 'Medium'"
        ))

        db.session.commit()

        print("Severity column added successfully.")



    admin_username = os.environ.get(

        "SURAKSHA_ADMIN_USERNAME", "admin"

    ).strip().lower()



    admin_password = os.environ.get("SURAKSHA_ADMIN_PASSWORD")



    if not admin_password:

        admin_password = "ChangeMe123!"



    existing_admin = User.query.filter_by(role="admin").first()



    if not existing_admin:

        admin = User(

            full_name="SURAKSHA Administrator",

            username=admin_username,

            password_hash=generate_password_hash(admin_password),

            role="admin"

        )



        db.session.add(admin)

        db.session.commit()



        print("Initial admin account created.")

        print("Admin username:", admin_username)

        print("Change the default admin password before deployment.")





# ==================================================

# 15. START APPLICATION

# ==================================================



if __name__ == "__main__":

    app.run(debug=True)
