from re import search

from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy, query, query
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
from functools import wraps
import os

from routes import staff, trek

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

        if user is None or not check_password_hash(user.password, password):
            flash("Invalid email or password.")
            return redirect(url_for("login"))

        if user.status != "active":
            flash("Your account has been deactivated.")
            return redirect(url_for("login"))

        if user.role == "staff":
            if (
                user.staff_profile is None
                or user.staff_profile.approval_status != "approved"
            ):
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
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(
        role="trekker"
    ).count()
    total_staff = User.query.filter_by(
        role="staff"
    ).count()
    total_bookings = Booking.query.count()

    pending_staff = StaffProfile.query.filter_by(
        approval_status="pending"
    ).count()

    recent_bookings = Booking.query.order_by(
        Booking.booking_date.desc()
    ).limit(5).all()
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
            treks = Trek.query.filter(
                (Trek.id == int(search)) | Trek.trek_name.ilike(f"%{search}%")).all()   
        else:
            treks = Trek.query.filter(
                Trek.trek_name.ilike(f"%{search}%")).all()

    else:
        treks = Trek.query.all()

    return render_template("admin/treks.html", treks=treks, search=search)  

@app.route("/admin/trek/add", methods=["GET", "POST"])
@login_required
@role_required("admin")
def add_trek():
    if request.method == "POST":
        trek_name = request.form.get("trek_name")
        location = request.form.get("location")
        difficulty = request.form.get("difficulty")
        duration = request.form.get("duration")
        available_slots = request.form.get("available_slots")
        status = request.form.get("status")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date")
        description = request.form.get("description")
        trek = Trek(trek_name=trek_name,location=location,
            difficulty=difficulty,
            duration=int(duration),
            available_slots=int(available_slots),
            status=status,
            start_date=datetime.strptime(start_date,"%Y-%m-%d").date() if start_date else None,
            end_date=datetime.strptime(end_date,"%Y-%m-%d").date() if end_date else None,
            description=description
        )
        db.session.add(trek)
        db.session.commit()
        flash("Trek added successfully.")

        return redirect(url_for("manage_treks"))    
    return render_template("admin/add_trek.html")

@app.route("/admin/trek/edit/<int:trek_id>", methods=["GET", "POST"])
@login_required
@role_required("admin")
def edit_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    if request.method == "POST":
        trek.trek_name = request.form.get("trek_name")
        trek.location = request.form.get("location")
        trek.difficulty = request.form.get("difficulty")
        trek.duration = int(request.form.get("duration"))
        trek.available_slots = int(request.form.get("available_slots"))
        trek.status = request.form.get("status")
        trek.description = request.form.get("description")
        start_date = request.form.get("start_date")
        end_date = request.form.get("end_date")
        trek.start_date = (datetime.strptime(start_date, "%Y-%m-%d").date()if start_date else None)
        trek.end_date = (datetime.strptime(end_date, "%Y-%m-%d").date()if end_date else None)

        db.session.commit()
        flash("Trek updated successfully.")
    
        return redirect(url_for("manage_treks"))

    return render_template("admin/edit_trek.html", trek=trek)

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
    return render_template(
        "admin/staff.html",
        staff_members=staff_members,
        search=search
    )
    
@app.route("/admin/staff/approve/<int:staff_id>", methods=["POST"])
@login_required
@role_required("admin")
def approve_staff(staff_id):
    staff = User.query.get_or_404(staff_id)
    if staff.role != "staff" or staff.staff_profile is None:
        flash("Invalid staff account.")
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

    if staff.staff_profile and staff.staff_profile.assigned_treks:
        flash("Cannot delete a staff member with assigned treks.")
        return redirect(url_for("manage_staff"))

    db.session.delete(staff)
    db.session.commit()

    flash("Staff deleted successfully.")

    return redirect(url_for("manage_staff"))

@app.route("/admin/users")
@login_required
@role_required("admin")
def manage_users():
    search = request.args.get("search", "").strip()
    query = User.query.filter_by(role="trekker")
    if search:
        if search.isdigit():
            query = query.filter(
                (User.id == int(search)) | User.name.ilike(f"%{search}%")
            )
        else:
            query = query.filter(
                User.name.ilike(f"%{search}%")
            )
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

@app.route("/admin/user/assign/<int:user_id>", methods=["POST"])
@login_required
@role_required("admin")
def assign_staff(trek_id):
    trek = Trek.query.get_or_404(trek_id)
    approved_staff = StaffProfile.query.filter_by(
        approval_status="approved"
    ).all()

    approved_staff = [
        staff for staff in approved_staff
        if staff.user.status == "active"
    ]

    if request.method == "POST":
        staff_id = request.form.get("staff_id")
        if staff_id:
            staff = StaffProfile.query.get_or_404(
                int(staff_id)
            )

            if (staff.approval_status != "approved" or staff.user.status != "active"):
                flash("Only active approved staff can be assigned.")
                return redirect(
                    url_for("assign_staff", trek_id=trek.id)
                )
            trek.assigned_staff_id = staff.id

        else:
            trek.assigned_staff_id = None

        db.session.commit()

        flash("Staff assignment updated successfully.")

        return redirect(url_for("manage_treks"))
    return render_template("admin/assign_staff.html", trek=trek, approved_staff=approved_staff)
    
@app.route("/admin/bookings")
@login_required
@role_required("admin")
def admin_bookings():
    status = request.args.get("status", "")
    query = Booking.query
    if status:
        query = query.filter_by(booking_status=status)
    
    bookings = query.order_by(
        Booking.booking_date.desc()
    ).all()

    return render_template(
        "admin/bookings.html",
        bookings=bookings,
        status=status
    )

    
@app.route("/staff/dashboard")
@login_required
@role_required("staff")
def staff_dashboard():
    user = User.query.get(session["user_id"])
    staff_profile = user.staff_profile
    assigned_treks = Trek.query.filter_by(
        assigned_staff_id=staff_profile.id
    ).all()
    trek_data = []

    for trek in assigned_treks:
        registered_count = Booking.query.filter(
            Booking.trek_id == trek.id, Booking.booking_status != "Cancelled").count()

        trek_data.append({
            "trek": trek,"registered_count": registered_count})
    
    return render_template(
        "staff/dashboard.html", user = user, trek_data=trek_data)
    

@app.route("/staff/profile", methods=["GET", "POST"])
@login_required
@role_required("staff")
def staff_profile():

    user = User.query.get(session["user_id"])
    profile = user.staff_profile
    if request.method == "POST":
        user.name = request.form.get("name")
        user.phone = request.form.get("phone")

        profile.experience = int(
            request.form.get("experience", 0)
        )
        profile.emergency_contact = request.form.get(
            "emergency_contact"
        )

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
    staff_profile = user.staff_profile
    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != staff_profile.id:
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
    staff_profile = user.staff_profile
    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != staff_profile.id:
        flash("You cannot manage this trek.")
        return redirect(url_for("staff_dashboard"))

    if request.method == "POST":
        available_slots = request.form.get("available_slots")
    status = request.form.get("status")
    allowed_status = ["Open","Closed","Completed"]

    if status not in allowed_status:
        flash("Invalid trek status.")
        return redirect(
            url_for(
                "staff_update_trek",
                trek_id=trek.id
            )
        )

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

    return redirect(
        url_for("staff_dashboard")
    )

    return render_template(
        "staff/update_trek.html",
        trek=trek
    )


@app.route("/staff/trek/<int:trek_id>/participants")
@login_required
@role_required("staff")
def trek_participants(trek_id):

    user = User.query.get(session["user_id"])
    staff_profile = user.staff_profile
    trek = Trek.query.get_or_404(trek_id)

    if trek.assigned_staff_id != staff_profile.id:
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


@app.route("/staff/booking/update/<int:booking_id>", methods=["POST"])
@login_required
@role_required("staff")
def update_participant_booking(booking_id):
    user = User.query.get(session["user_id"])   
    staff_profile = user.staff_profile
    booking = Booking.query.get_or_404(booking_id)

    if booking.trek.assigned_staff_id != staff_profile.id:
        flash("You cannot manage this booking.")
        return redirect(url_for("staff_dashboard"))

    booking_status = request.form.get("booking_status")

    allowed_status = ["Booked", "Cancelled", "Completed"]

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
        url_for(
            "trek_participants",
            trek_id=booking.trek_id
        )
    )
    
@app.route("/trekker/dashboard")
@login_required
@role_required("trekker")
def trekker_dashboard():
    user = User.query.get(session["user_id"])
    available_treks = Trek.query.filter_by(
        status="Open"
    ).all()

    booked_treks = Booking.query.filter_by(
        user_id=user.id
    ).all()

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

    return render_template(
        "trekker/profile.html",
        user=user
    )
    
@app.route("/trekker/treks")
@login_required
@role_required("trekker")
def browse_treks():

    difficulty = request.args.get(
        "difficulty",
        ""
    )

    location = request.args.get(
        "location",
        ""
    ).strip()

    query = Trek.query.filter_by(
        status="Open"
    )

    if difficulty:
        query = query.filter_by(
            difficulty=difficulty
        )

    if location:
        query = query.filter(
            Trek.location.ilike(
                f"%{location}%"
            )
        )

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
    
@app.route("/trekker/trek/book/<int:trek_id>", methods=["POST"])
@login_required
@role_required("trekker")
def book_trek(trek_id):
    trek = Trek.query.get_or_404(trek_id)   
    user_id = session["user_id"]
    if trek.status != "Open":
        flash("This trek is not open for booking.")
        return redirect(
            url_for("trekker_trek_details",trek_id=trek.id)
        )

    if trek.available_slots <= 0:
        flash("No slots are available for this trek.")
        return redirect(
            url_for(
                "trekker_trek_details",
                trek_id=trek.id
            )
        )
    # duplicate booking
    existing_booking = Booking.query.filter_by(
        user_id=user_id,
        trek_id=trek.id
    ).first()

    if existing_booking:
        flash("You have already booked this trek.")
        return redirect(
            url_for(
                "trekker_trek_details",
                trek_id=trek.id
            )
        )
    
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
    ).order_by(
        Booking.booking_date.desc()
    ).all()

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