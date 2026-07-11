from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os

app = Flask(__name__)

base_dir = os.path.abspath(os.path.dirname(__file__))
database_folder = os.path.join(base_dir, "database")
os.makedirs(database_folder, exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(database_folder, "trekking.db")
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = "trek-secret-key"

db = SQLAlchemy(app)
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    phone = db.Column(db.String(15))
    role = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default="active")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    bookings = db.relationship("Booking", backref="user", lazy=True)
    staff_profile = db.relationship("StaffProfile", backref="user", uselist=False)
class StaffProfile(db.Model):
    __tablename__ = "staff_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    experience = db.Column(db.Integer, default=0)
    approval_status = db.Column(db.String(20), default="pending")
    emergency_contact = db.Column(db.String(15))
    assigned_treks = db.relationship("Trek",backref="staff",lazy=True)
class Trek(db.Model):
    __tablename__ = "treks"
    id = db.Column(db.Integer, primary_key=True)
    trek_name = db.Column(db.String(100), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False)
    duration = db.Column(db.Integer, nullable=False)
    available_slots = db.Column(db.Integer, nullable=False)
    assigned_staff_id = db.Column(db.Integer, db.ForeignKey("staff_profiles.id"), nullable=True)
    status = db.Column(db.String(20), default="Pending")
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    description = db.Column(db.Text)
    bookings = db.relationship("Booking", backref="trek",lazy=True)
class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"),nullable=False)
    trek_id = db.Column(db.Integer,db.ForeignKey("treks.id"),nullable=False)
    booking_date = db.Column(db.DateTime,default=datetime.utcnow)
    booking_status = db.Column(db.String(20),default="Booked")
    payment_status = db.Column(db.String(20),default="Pending")
    
def login_required(function):
    @wraps(function)
    def decorated_function(*args, **kwargs):

        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return decorated_function

def role_required(role):
    def decorator(function):
        @wraps(function)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))

            if session.get("role") != role:
                flash("You are not authorized to access this page.")
                return redirect(url_for("home"))

            return function(*args, **kwargs)
        return decorated_function
    return decorator

@app.route("/")
def home():
    return render_template("home.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")
        phone = request.form.get("phone")
        role = request.form.get("role")
        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("Email already registered.")
            return redirect(url_for("register"))

        if role not in ["trekker", "staff"]:
            flash("Invalid role selected.")
            return redirect(url_for("register"))

        new_user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            phone=phone,
            role=role,
            status="active"
        )

        db.session.add(new_user)
        db.session.commit()

        if role == "staff":
            staff_profile = StaffProfile(
                user_id=new_user.id,
                approval_status="pending"
            )

            db.session.add(staff_profile)
            db.session.commit()

        flash("Registration successful. Please login.")
        return redirect(url_for("login"))
    return render_template("auth/register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = User.query.filter_by(email=email).first()

        if user is None:
            flash("Invalid email or password.")
            return redirect(url_for("login"))

        if not check_password_hash(user.password, password):
            flash("Invalid email or password.")
            return redirect(url_for("login"))

        if user.status != "active":
            flash("Your account has been deactivated.")
            return redirect(url_for("login"))

        if user.role == "staff":
            if user.staff_profile.approval_status != "approved":
                flash("Your staff account is waiting for Admin approval.")
                return redirect(url_for("login"))

        session["user_id"] = user.id
        session["name"] = user.name
        session["role"] = user.role

        if user.role == "admin":
            return redirect(url_for("admin_dashboard"))

        elif user.role == "staff":
            return redirect(url_for("staff_dashboard"))

        else:
            return redirect(url_for("trekker_dashboard"))

    return render_template("auth/login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.")
    return redirect(url_for("login"))

@app.route("/admin/dashboard")
@login_required
@role_required("admin")
def admin_dashboard():
    return render_template(
        "admin/dashboard.html"
    )
    
@app.route("/staff/dashboard")
@login_required
@role_required("staff")
def staff_dashboard():
    return render_template(
        "staff/dashboard.html"
    )
    
@app.route("/trekker/dashboard")
@login_required
@role_required("trekker")
def trekker_dashboard():
    return render_template(
        "trekker/dashboard.html"
    )
    
def create_database():
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(
            email="admin@trek.com"
        ).first()
        if admin is None:
            admin = User(
                name="Admin",
                email="admin@trek.com",
                password=generate_password_hash("admin123"),
                role="admin",
                status="active"
            )

            db.session.add(admin)
            db.session.commit()
            print("Admin created successfully")

        else:
            print("Admin already exists")

        print("Database created successfully")


if __name__ == "__main__":
    create_database()
    app.run(debug=True)