import os
from datetime import datetime, timedelta

from flask import Flask, render_template, request, redirect, url_for, session
from config import Config
from models import db, Member, Admin

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)

DEFAULT_ADMIN_PASSWORD = os.environ.get("ADMIN_BOOTSTRAP_PASSWORD")

with app.app_context():
    os.makedirs("instance", exist_ok=True)
    db.create_all()

    if not Admin.query.filter_by(username="admin").first():
        if not DEFAULT_ADMIN_PASSWORD:
            raise RuntimeError("ADMIN_BOOTSTRAP_PASSWORD environment variable not set")

        admin = Admin(username="admin")
        admin.set_password(DEFAULT_ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/membership", methods=["GET", "POST"])
def membership():
    if request.method == "POST":
        member = Member(
            name=request.form["name"],
            location=request.form["location"],
            phone=request.form["phone"],
            email=request.form.get("email"),
            interest=request.form["interest"]
        )
        db.session.add(member)
        db.session.commit()
        return redirect(url_for("index"))

    return render_template("membership.html")


@app.route("/donate")
def donate():
    return render_template("donate.html")


@app.route("/activities")
def activities():
    return render_template("activities.html")


@app.route("/transparency")
def transparency():
    return render_template("transparency.html")


MAX_ATTEMPTS = 5
LOCK_TIME_MINUTES = 15


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None

    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        admin = Admin.query.filter_by(username=username).first()

        if not admin:
            error = "Invalid credentials"
            return render_template("admin/login.html", error=error)

        if admin.is_locked():
            remaining = int((admin.lock_until - datetime.utcnow()).total_seconds() / 60) + 1
            error = f"Account locked. Try again in {remaining} minutes."
            return render_template("admin/login.html", error=error)

        if admin.check_password(password):
            admin.failed_attempts = 0
            admin.lock_until = None
            db.session.commit()
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))

        admin.failed_attempts += 1

        if admin.failed_attempts >= MAX_ATTEMPTS:
            admin.lock_until = datetime.utcnow() + timedelta(minutes=LOCK_TIME_MINUTES)
            error = "Too many failed attempts. Account locked for 15 minutes."
        else:
            remaining = MAX_ATTEMPTS - admin.failed_attempts
            error = f"Invalid credentials. {remaining} attempts remaining."

        db.session.commit()

    return render_template("admin/login.html", error=error)


@app.route("/admin/dashboard")
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    member_count = Member.query.count()

    return render_template(
        "admin/dashboard.html",
        member_count=member_count,
        trees=15,
        plastic=18,
        funds=1000
    )


@app.route("/admin/members")
def admin_members():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    members = Member.query.order_by(Member.joined_on.desc()).all()
    return render_template("admin/members.html", members=members)


@app.route("/admin/members/edit/<int:member_id>", methods=["GET", "POST"])
def admin_edit_member(member_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    member = Member.query.get_or_404(member_id)

    if request.method == "POST":
        member.name = request.form["name"]
        member.location = request.form["location"]
        member.phone = request.form["phone"]
        member.email = request.form.get("email")
        member.interest = request.form["interest"]
        db.session.commit()
        return redirect(url_for("admin_members"))

    return render_template("admin/edit_member.html", member=member)


@app.route("/admin/members/delete-confirm/<int:member_id>")
def admin_delete_confirm(member_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    member = Member.query.get_or_404(member_id)
    return render_template("admin/delete_member.html", member=member)


@app.route("/admin/members/delete/<int:member_id>", methods=["POST"])
def admin_delete_member(member_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    member = Member.query.get_or_404(member_id)
    db.session.delete(member)
    db.session.commit()
    return redirect(url_for("admin_members"))


@app.route("/admin/profile", methods=["GET", "POST"])
def admin_profile():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    admin = Admin.query.first()
    error = None
    success = None

    if request.method == "POST":
        username = request.form["username"]
        current_password = request.form["current_password"]
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")

        if not admin.check_password(current_password):
            error = "Current password is incorrect"
        elif new_password:
            if new_password != confirm_password:
                error = "New passwords do not match"
            elif len(new_password) < 6:
                error = "New password must be at least 6 characters"
            else:
                admin.set_password(new_password)
                admin.username = username
                db.session.commit()
                success = "Profile updated successfully"
        else:
            admin.username = username
            db.session.commit()
            success = "Profile updated successfully"

    return render_template(
        "admin/profile.html",
        admin=admin,
        error=error,
        success=success
    )


@app.route("/admin/logout-confirm")
def admin_logout_confirm():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    return render_template("admin/logout_confirm.html")


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
