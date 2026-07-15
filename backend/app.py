from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy, query
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from functools import wraps
import os
from re import search

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

PROJECT_DIR = os.path.dirname(BASE_DIR)

TEMPLATE_DIR = os.path.join(PROJECT_DIR,"frontend","templates")

STATIC_DIR = os.path.join(PROJECT_DIR, "frontend","static")

app = Flask(__name__,template_folder=TEMPLATE_DIR,static_folder=STATIC_DIR)

database_folder = os.path.join(BASE_DIR, "database")
os.makedirs(database_folder, exist_ok=True)

app.config["SQLALCHEMY_DATABASE_URI"] = ("sqlite:///" + os.path.join(database_folder, "trekking.db"))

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
    
class Trek(db.Model):
    __tablename__ = "treks"
    id = db.Column(db.Integer, primary_key=True)
    trek_name = db.Column(db.String(100),nullable=False)
    location = db.Column(db.String(100),nullable=False)
    difficulty = db.Column(db.String(20),nullable=False)
    duration = db.Column(db.Integer,nullable=False)
    available_slots = db.Column(db.Integer,nullable=False)
    assigned_staff_id = db.Column(db.Integer,db.ForeignKey("users.id"),nullable=True)
    status = db.Column(db.String(20),default="Pending")
    start_date = db.Column(db.Date)
    end_date = db.Column(db.Date)
    description = db.Column(db.Text)
    assigned_staff = db.relationship("User",foreign_keys=[assigned_staff_id],backref="assigned_treks")
    bookings = db.relationship("Booking",backref="trek",lazy=True)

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
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "")

        if not name or not email or not password or not phone or not role:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))
        
        if len(name) < 3:
            flash("Name must be at least 3 ch long.","danger")
            return redirect(url_for("register"))
        
        if len(password) < 6:
            flash("Password must be at least 6 ch long.","danger")
            return redirect(url_for("register"))

        if not phone.isdigit() or len(phone) != 10:
            flash("No must contain exactly 10 digits.","danger")
            return redirect(url_for("register"))

        if role not in ["trekker", "staff"]:
            flash("Please select a valid role.","danger")
            return redirect(url_for("register"))

        # Check existing user
        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash("You are an existing user. Please login.","warning")
            return redirect(url_for("login"))

        # Create user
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

        # Create staff profile
        if role == "staff":
            staff_profile = StaffProfile(user_id=new_user.id,approval_status="pending")
            
            db.session.add(staff_profile)
            db.session.commit()

        flash("Account created successfully. Please login.","success")
        return redirect(url_for("login"))
    return render_template("auth/register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.")
            return redirect(url_for("login"))
        
        user = User.query.filter_by(email=email).first()
        if user is None:
            flash("Invalid email or password.")
            return redirect(url_for("login"))
        
        if not check_password_hash(user.password, password):
            flash("Invalid email or password.")
            return redirect(url_for("login"))
        
        if(user.status != "active"):
            flash("Your account is not active. Please contact the admin.")
            return redirect(url_for("login"))
        
        if user.role == "staff":
            if(user.staff_profile is None or user.staff_profile.approval_status != "approved"):
                flash("Your staff account is not approved yet. Please wait for approval.")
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
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role="trekker").count()
    total_staff = User.query.filter_by(role="staff").count()
    total_bookings = Booking.query.count()
    pending_staff = StaffProfile.query.filter_by(approval_status="pending").count()
    recent_bookings = Booking.query.order_by(Booking.booking_date.desc()).limit(5).all()
    return render_template(
        "admin/dashboard.html",
        total_treks=total_treks,
        total_users=total_users,
        total_staff=total_staff,
        total_bookings=total_bookings,
        pending_staff=pending_staff,
        recent_bookings=recent_bookings
    )

@app.route("/admin/treks")
@login_required
@role_required("admin")
def manage_treks():
    search = request.args.get("search", "").strip()
    if search:
        if search.isdigit():
            treks = Trek.query.filter((Trek.id == int(search)) | Trek.trek_name.ilike(f"%{search}%")).all()   
        else:
            treks = Trek.query.filter(Trek.trek_name.ilike(f"%{search}%")).all()
    else:
        treks = Trek.query.all()
    return render_template("admin/treks.html", treks=treks, search=search)  


@app.route("/admin/trek/add", methods=["GET", "POST"])
@login_required
@role_required("admin")
def add_trek():
    if request.method == "POST":
        trek_name = request.form.get("trek_name", "").strip()
        location = request.form.get("location", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        duration = request.form.get("duration", "").strip()
        available_slots = request.form.get("available_slots", "").strip()
        status = request.form.get("status", "").strip()
        description = request.form.get("description", "").strip()
        start_date = request.form.get("start_date", "").strip()
        end_date = request.form.get("end_date", "").strip()
        
        if (not trek_name or not location or not difficulty or not duration or not available_slots or not status or not start_date or not end_date):
            flash("All trek fields are required.","danger")
            return redirect(url_for("add_trek"))
        try:
            duration = int(duration)
            available_slots = int(available_slots)
        except ValueError:
            flash("Duration and available slots must be valid numbers.","danger")
            return redirect(url_for("add_trek"))

        if duration <= 0:
            flash("Duration must be greater than 0.","danger")
            return redirect(url_for("add_trek"))

        if available_slots < 0:
            flash("Available slots cannot be negative.","danger")
            return redirect(url_for("add_trek"))

        try:
            parsed_start_date = datetime.strptime(start_date,"%Y-%m-%d").date()
            parsed_end_date = datetime.strptime(end_date,"%Y-%m-%d").date()

        except ValueError:
            flash("Please enter valid trek dates.","danger")
            return redirect(url_for("add_trek"))

        if parsed_start_date < date.today():
            flash("Start date cannot be before today's date.","danger")
            return redirect(url_for("add_trek"))

        if parsed_end_date <= parsed_start_date:
            flash("End date must be after start date.","danger")
            return redirect(url_for("add_trek"))

        if difficulty not in ["Easy", "Moderate", "Hard"]:
            flash("Please select a level.","danger")
            return redirect(url_for("add_trek"))

        if status not in ["Open", "Closed"]:
            flash("Please select a valid trek status.","danger")
            return redirect(url_for("add_trek"))

        new_trek = Trek(
            trek_name=trek_name,
            location=location,
            difficulty=difficulty,
            duration=duration,
            available_slots=available_slots,
            status=status,
            description=description,
            start_date=parsed_start_date,
            end_date=parsed_end_date
        )
        
        db.session.add(new_trek)
        db.session.commit()

        flash("Trek added successfully.","success")

        return redirect(url_for("manage_treks"))
    
    return render_template("admin/add_trek.html",today=date.today().strftime("%Y-%m-%d"))


@app.route("/admin/trek/edit/<int:trek_id>", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    
    if request.method == "POST":
        trek_name = request.form.get("trek_name", "").strip()
        location = request.form.get("location", "").strip()
        difficulty = request.form.get("difficulty", "").strip()
        duration = request.form.get("duration", "").strip()
        available_slots = request.form.get("available_slots", "").strip()
        status = request.form.get("status", "").strip()
        description = request.form.get("description", "").strip()
        start_date = request.form.get("start_date", "").strip()
        end_date = request.form.get("end_date", "").strip()

        if (not trek_name or not location or not difficulty or not duration or not available_slots or not status or not start_date or not end_date):
            flash("All trek fields are required.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))
        
        try:
            duration = int(duration)
            available_slots = int(available_slots)

        except ValueError:
            flash("Duration and available slots must be valid numbers.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if duration <= 0:
            flash("Duration must be greater than 0.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if available_slots < 0:
            flash("Available slots cannot be negative.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))
        
        try:
            parsed_start_date = datetime.strptime(start_date,"%Y-%m-%d").date()
            parsed_end_date = datetime.strptime(end_date,"%Y-%m-%d").date()
        except ValueError:
            flash("Please enter valid trek dates.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if parsed_start_date < date.today():
            flash("Start date cannot be before today's date.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if parsed_end_date <= parsed_start_date:
            flash("End date must be after start date.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if difficulty not in ["Easy", "Moderate", "Hard"]:
            flash("Please select a valid difficulty level.","danger")
            return redirect(url_for("edit_trek",trek_id=trek.id))

        if status not in ["Open", "Closed"]:
            flash(
                "Please select a valid trek status.",
                "danger"
            )
            return redirect(
                url_for("edit_trek",trek_id=trek.id))

        trek.trek_name = trek_name
        trek.location = location
        trek.difficulty = difficulty
        trek.duration = duration
        trek.available_slots = available_slots
        trek.status = status
        trek.description = description
        trek.start_date = parsed_start_date
        trek.end_date = parsed_end_date

        db.session.commit()
        flash("Trek updated successfully.","success")
        return redirect(url_for("manage_treks"))
    
    return render_template(
        "admin/edit_trek.html",
        trek=trek, today=date.today().strftime("%Y-%m-%d"))


@app.route("/admin/trek/delete/<int:trek_id>", methods=["POST"])
@login_required
@role_required("admin")
def delete_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if trek.bookings:
        flash("Cannot delete a trek with booking records.")
        return redirect(url_for("manage_treks"))

    db.session.delete(trek)
    db.session.commit()

    flash("Trek removed successfully.")
    return redirect(url_for("manage_treks"))


@app.route("/admin/staff")
@login_required
@role_required("admin")
def manage_staff():
    search = request.args.get("search", "").strip()

    query = User.query.filter_by(role="staff")

    if search:
        if search.isdigit():
            query = query.filter((User.id == int(search)) | User.name.ilike(f"%{search}%"))

        else:
            query = query.filter(User.name.ilike(f"%{search}%"))

    staff_members = query.all()

    total_staff = User.query.filter_by(role="staff").count()

    approved_staff = (
        User.query
        .join(StaffProfile)
        .filter(
            User.role == "staff",
            StaffProfile.approval_status == "approved"
        ).count()
    )

    pending_staff = (
        User.query
        .join(StaffProfile)
        .filter(
            User.role == "staff",
            StaffProfile.approval_status == "pending"
        ).count()
    )

    blacklisted_staff = User.query.filter_by(
        role="staff",
        status="blacklisted"
    ).count()

    return render_template(
        "admin/staff.html",
        staff_members=staff_members,
        search=search,
        total_staff=total_staff,
        approved_staff=approved_staff,
        pending_staff=pending_staff,
        blacklisted_staff=blacklisted_staff
    )
    


@app.route("/admin/staff/approve/<int:staff_id>", methods=["POST"])
@login_required
@role_required("admin")
def approve_staff(staff_id):
    staff = User.query.get_or_404(staff_id)

    if staff.role != "staff" or staff.staff_profile is None:
        flash("Invalid staff account.")
        return redirect(url_for("manage_staff"))

    if staff.staff_profile.approval_status == "approved":
        flash("Staff member is already approved.")
        return redirect(url_for("manage_staff"))

    staff.staff_profile.approval_status = "approved"

    db.session.commit()

    flash("Staff approved successfully.")

    return redirect(url_for("manage_staff"))


@app.route("/admin/staff/blacklist/<int:staff_id>", methods=["POST"])
@login_required
@role_required("admin")
def blacklist_staff(staff_id):
    staff = User.query.get_or_404(staff_id)

    if staff.role != "staff":
        flash("Invalid staff account.")
        return redirect(url_for("manage_staff"))

    if staff.status == "blacklisted":
        flash("Staff member is already blacklisted.")
        return redirect(url_for("manage_staff"))

    staff.status = "blacklisted"

    db.session.commit()

    flash("Staff blacklisted successfully.")

    return redirect(url_for("manage_staff"))


@app.route("/admin/staff/activate/<int:staff_id>", methods=["POST"])
@login_required
@role_required("admin")
def activate_staff(staff_id):   
    staff = User.query.get_or_404(staff_id)

    if staff.role != "staff":
        flash("Invalid staff account.")
        return redirect(url_for("manage_staff"))

    if staff.status == "active":
        flash("Staff account is already active.")
        return redirect(url_for("manage_staff"))

    staff.status = "active"

    db.session.commit()

    flash("Staff activated successfully.")

    return redirect(url_for("manage_staff"))


@app.route("/admin/staff/delete/<int:staff_id>", methods=["POST"])
@login_required
@role_required("admin")
def delete_staff(staff_id): 
    staff = User.query.get_or_404(staff_id)

    if staff.role != "staff":
        flash("Invalid staff account.")
        return redirect(url_for("manage_staff"))

    if staff.assigned_treks:
        flash("Cannot remove this staff member because they are assigned to a trek.")
        return redirect(url_for("manage_staff"))

    if staff.staff_profile:
        db.session.delete(staff.staff_profile)

    db.session.delete(staff)

    db.session.commit()

    flash("Staff removed successfully.")

    return redirect(url_for("manage_staff"))

@app.route("/admin/users")
@login_required
@role_required("admin")
def manage_users():
    search = request.args.get("search", "").strip()
    query = User.query.filter_by(role="trekker")
    if search:
        if search.isdigit():
            query = query.filter((User.id == int(search)) | User.name.ilike(f"%{search}%"))
        else:
            query = query.filter(User.name.ilike(f"%{search}%"))
    users = query.all()

    return render_template(
        "admin/users.html",
        users=users,
        search=search
    )

@app.route("/admin/user/blacklist/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def blacklist_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.role != "trekker":
        flash("Invalid trekker account.")
        return redirect(url_for("manage_users"))
    user.status = "blacklisted"

    db.session.commit()

    flash("User blacklisted successfully.")

    return redirect(url_for("manage_users"))   


@app.route("/admin/user/activate/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def activate_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.role != "trekker":
        flash("Invalid trekker account.")
        return redirect(url_for("manage_users"))
    user.status = "active"

    db.session.commit()

    flash("User activated successfully.")

    return redirect(url_for("manage_users"))


@app.route("/admin/trek/assign/<int:trek_id>", methods=["GET", "POST"])
@login_required
@role_required("admin")
def assign_staff(trek_id):
    trek = Trek.query.get_or_404(trek_id)

    staff_members = (
        User.query
        .join(StaffProfile)
        .filter(
            User.role == "staff",
            User.status == "active",
            StaffProfile.approval_status == "approved"
        ).all()
    )

    if request.method == "POST":
        staff_id = request.form.get("staff_id")

        if not staff_id:
            flash("Please select a staff member.")
            return redirect(url_for("assign_staff", trek_id=trek.id))

        staff = User.query.get_or_404(int(staff_id))

        if trek.assigned_staff_id == staff.id:
            flash(f"{staff.name} is already assigned to this trek.")
            return redirect(url_for("manage_treks"))

        old_staff_id = trek.assigned_staff_id
        trek.assigned_staff_id = staff.id

        db.session.commit()

        if old_staff_id is None:
            flash(f"{staff.name} assigned successfully.")

        else:
            flash(f"Staff updated successfully to {staff.name}.")

        return redirect(url_for("manage_treks"))

    return render_template(
        "admin/assign_staff.html",
        trek=trek,
        staff_members=staff_members
    )
    
@app.route("/admin/bookings")
@login_required
@role_required("admin")
def admin_bookings():
    status = request.args.get("status", "").strip()

    query = Booking.query

    if status in ["Booked", "Cancelled", "Completed"]:
        query = query.filter_by(booking_status=status)

    bookings = query.order_by(
        Booking.booking_date.desc()
    ).all()

    total_bookings = Booking.query.count()

    active_bookings = Booking.query.filter_by(
        booking_status="Booked"
    ).count()

    completed_bookings = Booking.query.filter_by(
        booking_status="Completed"
    ).count()

    cancelled_bookings = Booking.query.filter_by(
        booking_status="Cancelled"
    ).count()

    return render_template(
        "admin/bookings.html",
        bookings=bookings,
        status=status,
        total_bookings=total_bookings,
        active_bookings=active_bookings,
        completed_bookings=completed_bookings,
        cancelled_bookings=cancelled_bookings
    )

    
@app.route("/staff/dashboard")
@login_required
@role_required("staff")
def staff_dashboard():
    user = User.query.get(session["user_id"])

    assigned_treks = Trek.query.filter_by(
        assigned_staff_id=user.id
    ).all()

    trek_data = []

    for trek in assigned_treks:
        registered_count = Booking.query.filter(
            Booking.trek_id == trek.id,
            Booking.booking_status != "Cancelled"
        ).count()

        trek_data.append({
            "trek": trek,
            "registered_count": registered_count
        })

    return render_template(
        "staff/dashboard.html",
        user=user,
        trek_data=trek_data
    )


@app.route("/staff/profile", methods=["GET", "POST"])
@login_required
@role_required("staff")
def staff_profile():
    user = User.query.get(session["user_id"])
    profile = user.staff_profile

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        experience = request.form.get("experience", "0")
        emergency_contact = request.form.get(
            "emergency_contact", ""
        ).strip()

        if len(name) < 3:
            flash("Name must be at least 3 characters long.")
            return redirect(url_for("staff_profile"))

        if not phone.isdigit() or len(phone) != 10:
            flash("Phone number must contain exactly 10 digits.")
            return redirect(url_for("staff_profile"))

        if (not emergency_contact.isdigit() or len(emergency_contact) != 10):
            flash("Emergency contact must contain exactly 10 digits.")
            return redirect(url_for("staff_profile"))
        
        try:
            experience = int(experience)

        except ValueError:
            flash("Experience must be a valid number.")
            return redirect(url_for("staff_profile"))

        if experience < 0 or experience > 50:
            flash("Experience must be between 0 and 50 years.")
            return redirect(url_for("staff_profile"))

        user.name = name
        user.phone = phone

        profile.experience = experience
        profile.emergency_contact = emergency_contact

        db.session.commit()

        session["name"] = user.name

        flash("Profile updated successfully.")

        return redirect(url_for("staff_profile"))

    return render_template(
        "staff/profile.html",
        user=user,
        profile=profile
    )

@app.route("/staff/trek/<int:trek_id>")
@login_required
@role_required("staff")
def staff_trek_details(trek_id):
    user = User.query.get(session["user_id"])

    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != user.id:
        flash("You are not assigned to this trek.")

        return redirect(url_for("staff_dashboard"))

    participant_count = Booking.query.filter(
        Booking.trek_id == trek.id,
        Booking.booking_status != "Cancelled"
    ).count()

    return render_template(
        "staff/trek_details.html",
        trek=trek,
        participant_count=participant_count
    )


@app.route("/staff/trek/update/<int:trek_id>",methods=["GET", "POST"])
@login_required
@role_required("staff")
def staff_update_trek(trek_id):
    user = User.query.get(session["user_id"])

    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != user.id:
        flash("You cannot manage this trek.")

        return redirect(url_for("staff_dashboard"))

    if request.method == "POST":
        available_slots = request.form.get("available_slots","")
        status = request.form.get("status","")
        allowed_status = ["Open",
            "Closed",
            "Ongoing",
            "Completed"
        ]

        if not available_slots.isdigit():
            flash("Available slots must be a valid number.")
            return redirect(
                url_for("staff_update_trek",trek_id=trek.id))

        if int(available_slots) < 0:
            flash("Available slots cannot be negative.")

            return redirect(
                url_for("staff_update_trek", trek_id=trek.id))

        if status not in allowed_status:
            flash("Invalid trek status.")
            return redirect(url_for("staff_update_trek",trek_id=trek.id))

        trek.available_slots = int(available_slots)

        trek.status = status

        if status == "Completed":
            bookings = Booking.query.filter_by(
                trek_id=trek.id
            ).all()

            for booking in bookings:
                if booking.booking_status == "Booked":
                    booking.booking_status = "Completed"

        db.session.commit()

        flash("Trek updated successfully.")

        return redirect(url_for("staff_dashboard"))

    return render_template(
        "staff/update_trek.html",
        trek=trek
    )


@app.route("/staff/trek/<int:trek_id>/participants")
@login_required
@role_required("staff")
def trek_participants(trek_id):
    user = User.query.get(session["user_id"])
    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != user.id:
        flash("You cannot view participants of this trek.")

        return redirect(url_for("staff_dashboard"))

    bookings = Booking.query.filter_by(
        trek_id=trek.id
    ).all()

    return render_template(
        "staff/participants.html",
        trek=trek,
        bookings=bookings
    )


@app.route("/staff/booking/update/<int:booking_id>",methods=["POST"])
@login_required
@role_required("staff")
def update_participant_booking(booking_id):
    user = User.query.get(session["user_id"])

    booking = Booking.query.get_or_404(booking_id)

    if booking.trek.assigned_staff_id != user.id:
        flash("You cannot manage this booking.")

        return redirect(url_for("staff_dashboard"))

    booking_status = request.form.get("booking_status","")

    allowed_status = [
        "Booked","Cancelled","Completed"]

    if booking_status not in allowed_status:
        flash("Invalid booking status.")
        return redirect(
            url_for(
                "trek_participants",
                trek_id=booking.trek_id
            )
        )

    booking.booking_status = booking_status

    db.session.commit()

    flash("Participant booking status updated.")

    return redirect(
        url_for("trek_participants", trek_id=booking.trek_id))
    

@app.route("/trekker/dashboard")
@login_required
@role_required("trekker")
def trekker_dashboard():
    user = User.query.get(session["user_id"])
    available_treks = Trek.query.filter_by(status="Open").all()

    booked_treks = Booking.query.filter_by(user_id=user.id).all()

    return render_template(
        "trekker/dashboard.html",
        user=user,
        available_treks=available_treks,
        booked_treks=booked_treks
    )
    

@app.route("/trekker/profile", methods=["GET", "POST"])
@login_required
@role_required("trekker")
def trekker_profile():
    user = User.query.get(session["user_id"])

    if request.method == "POST":
        user.name = request.form.get("name")
        user.phone = request.form.get("phone")

        db.session.commit()

        session["name"] = user.name

        flash("Profile updated successfully.")

        return redirect(url_for("trekker_profile"))

    return render_template("trekker/profile.html",user=user)
    
@app.route("/trekker/treks")
@login_required
@role_required("trekker")
def browse_treks():
    difficulty = request.args.get("difficulty","")
    location = request.args.get("location","").strip()
    query = Trek.query.filter_by(status="Open")

    if difficulty:
        query = query.filter_by(difficulty=difficulty)

    if location:
        query = query.filter(Trek.location.ilike(f"%{location}%"))

    treks = query.all()

    return render_template(
        "trekker/treks.html",
        treks=treks,
        difficulty=difficulty,
        location=location
    )
    
@app.route("/trekker/trek/<int:trek_id>")
@login_required
@role_required("trekker")
def trekker_trek_details(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    existing_booking = Booking.query.filter_by(
        user_id=session["user_id"],
        trek_id=trek.id
    ).first()

    return render_template(
        "trekker/trek_details.html",
        trek=trek,
        existing_booking=existing_booking
    )
    
@app.route("/trekker/trek/<int:trek_id>/book", methods=["POST"])
@login_required
@role_required("trekker")
def book_trek(trek_id):

    user_id = session["user_id"]

    trek = Trek.query.get_or_404(trek_id)

    existing_booking = Booking.query.filter_by(
        user_id=user_id,
        trek_id=trek.id
    ).first()

    if existing_booking:
        flash("You have already booked this trek.")
        return redirect(
            url_for("trekker_trek_details",trek_id=trek.id))

    if trek.status != "Open":
        flash("This trek is not open for booking.")
        return redirect(
            url_for("trekker_trek_details",trek_id=trek.id))

    if trek.available_slots <= 0:
        flash("No slots available.")
        return redirect(
            url_for("trekker_trek_details",trek_id=trek.id))

    booking = Booking(
        user_id=user_id,
        trek_id=trek.id,
        booking_status="Booked",
        payment_status="Pending"
    )

    trek.available_slots -= 1

    db.session.add(booking)

    db.session.commit()

    flash("Trek booked successfully.")

    return redirect(url_for("my_bookings"))

@app.route("/trekker/bookings")
@login_required
@role_required("trekker")
def my_bookings():
    bookings = Booking.query.filter_by(
        user_id=session["user_id"]
    ).order_by(
        Booking.booking_date.desc()
    ).all()

    return render_template(
        "trekker/bookings.html",
        bookings=bookings
    )
    
@app.route("/trekker/booking/cancel/<int:booking_id>", methods=["POST"])
@login_required
@role_required("trekker")
def cancel_booking(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != session["user_id"]:
        flash("You cannot manage this booking.")
        return redirect(url_for("my_bookings"))

    if booking.booking_status != "Booked":
        flash("This booking cannot be cancelled.")
        return redirect(url_for("my_bookings"))
    
    booking.booking_status = "Cancelled"

    if booking.payment_status == "Paid":
        booking.payment_status = "Refunded"

    booking.trek.available_slots += 1

    db.session.commit()

    flash("Booking cancelled successfully.")

    return redirect(url_for("my_bookings"))


@app.route("/trekker/history")
@login_required
@role_required("trekker")
def trekking_history():

    bookings = Booking.query.filter_by(
        user_id=session["user_id"]
    ).order_by(Booking.booking_date.desc()).all()

    completed_count = Booking.query.filter_by(
        user_id=session["user_id"],
        booking_status="Completed"
    ).count()

    cancelled_count = Booking.query.filter_by(
        user_id=session["user_id"],
        booking_status="Cancelled"
    ).count()

    booked_count = Booking.query.filter_by(
        user_id=session["user_id"],
        booking_status="Booked"
    ).count()

    return render_template(
        "trekker/history.html",
        bookings=bookings,
        completed_count=completed_count,
        cancelled_count=cancelled_count,
        booked_count=booked_count
    )
    
@app.route("/trekker/payment/<int:booking_id>", methods=["GET", "POST"])
@login_required
@role_required("trekker")
def trekker_payment(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != session["user_id"]:
        flash("You are not allowed to access this booking.")
        return redirect(url_for("my_bookings"))

    if booking.booking_status == "Cancelled":
        flash("Payment cannot be completed for a cancelled booking.")
        return redirect(url_for("my_bookings"))

    if booking.payment_status == "Paid":
        flash("Payment has already been completed.")
        return redirect(url_for("my_bookings"))

    if request.method == "POST":
        booking.payment_status = "Paid"

        db.session.commit()

        flash("Payment completed successfully.")

        return redirect(url_for("my_bookings"))

    return render_template("trekker/payment.html",booking=booking)


@app.route("/trekker/payment/confirm/<int:booking_id>",methods=["POST"])
@login_required
@role_required("trekker")
def confirm_payment(booking_id):
    booking = Booking.query.get_or_404(booking_id)

    if booking.user_id != session["user_id"]:
        flash("You cannot manage this payment.")
        return redirect(url_for("my_bookings"))

    if booking.booking_status != "Booked":
        flash("Payment cannot be completed for this booking.")
        return redirect(url_for("my_bookings"))

    if booking.payment_status == "Paid":
        flash("Payment has already been completed.")
        return redirect(url_for("my_bookings"))

    booking.payment_status = "Paid"

    db.session.commit()

    flash("Payment completed successfully.")

    return redirect(url_for("my_bookings"))
    
    
def create_database():
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(email="admin@trek.com").first()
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