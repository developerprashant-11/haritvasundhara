import os
from datetime import datetime, timedelta
from flask_migrate import Migrate
from flask import Flask, render_template, request, redirect, url_for, session
from config import Config
from models import db, Member, Admin, ImpactStats, Activity, Initiative, FundLedger

app = Flask(__name__)
app.config.from_object(Config)
db.init_app(app)
migrate = Migrate(app, db)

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

    if not ImpactStats.query.first():
        stats = ImpactStats(
            trees_planted=15,
            plastic_collected=18,
            active_volunteers=12,
            funds_utilised=1000
        )
        db.session.add(stats)
        db.session.commit()


@app.route("/")
def index():
    stats = ImpactStats.query.first()
    initiatives = Initiative.query.order_by(Initiative.id.asc()).all()
    return render_template(
        "index.html",
        stats=stats,
        initiatives=initiatives
    )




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
def public_activities():
    activity_list = Activity.query.order_by(Activity.date.desc()).all()
    return render_template("activities.html", activities=activity_list)



@app.route("/transparency")
def transparency():
    funds = FundLedger.query.order_by(FundLedger.date.desc()).all()
    activities = Activity.query.order_by(Activity.date.desc()).all()

    total_received = sum(f.amount for f in funds if f.amount > 0)
    total_spent = abs(sum(f.amount for f in funds if f.amount < 0))
    balance = total_received - total_spent

    return render_template(
        "transparency.html",
        funds=funds,
        activities=activities,
        total_received=total_received,
        total_spent=total_spent,
        balance=balance
    )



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


@app.route("/admin/dashboard", methods=["GET", "POST"])
def admin_dashboard():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    stats = ImpactStats.query.first()
    member_count = Member.query.count()

    if request.method == "POST":
        stats.trees_planted = int(request.form["trees"])
        stats.plastic_collected = int(request.form["plastic"])
        stats.active_volunteers = int(request.form["volunteers"])
        stats.funds_utilised = int(request.form["funds"])

        db.session.commit()

        return redirect(url_for("admin_dashboard"))

    return render_template(
        "admin/dashboard.html",
        member_count=member_count,
        stats=stats
    )


@app.route("/admin/activities")
def admin_activities():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    activities = Activity.query.order_by(Activity.date.desc()).all()
    return render_template("admin/activities.html", activities=activities)


@app.route("/admin/activities/add", methods=["GET", "POST"])
def admin_add_activity():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    if request.method == "POST":
        activity = Activity(
            title=request.form["title"],
            date=datetime.strptime(request.form["date"], "%Y-%m-%d"),
            location=request.form["location"],
            metric_label=request.form.get("metric_label"),
            metric_value=request.form.get("metric_value"),
            description=request.form["description"]
        )
        db.session.add(activity)
        db.session.commit()
        return redirect(url_for("admin_activities"))

    return render_template("admin/add_activity.html")


@app.route("/admin/activities/edit/<int:activity_id>", methods=["GET", "POST"])
def admin_edit_activity(activity_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    activity = Activity.query.get_or_404(activity_id)

    if request.method == "POST":
        activity.title = request.form["title"]
        activity.date = datetime.strptime(request.form["date"], "%Y-%m-%d")
        activity.location = request.form["location"]
        activity.metric_label = request.form.get("metric_label")
        activity.metric_value = request.form.get("metric_value")
        activity.description = request.form["description"]

        db.session.commit()
        return redirect(url_for("admin_activities"))

    return render_template("admin/edit_activity.html", activity=activity)


@app.route("/admin/activities/delete/<int:activity_id>")
def admin_delete_activity_confirm(activity_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    activity = Activity.query.get_or_404(activity_id)
    return render_template("admin/delete_activity.html", activity=activity)


@app.route("/admin/activities/delete/<int:activity_id>", methods=["POST"])
def admin_delete_activity(activity_id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    activity = Activity.query.get_or_404(activity_id)
    db.session.delete(activity)
    db.session.commit()

    return redirect(url_for("admin_activities"))


@app.route("/admin/initiatives")
def admin_initiatives():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    initiatives = Initiative.query.all()
    return render_template("admin/initiatives.html", initiatives=initiatives)


@app.route("/admin/initiatives/add", methods=["GET", "POST"])
def add_initiative():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))
    if request.method == "POST":
        initiative = Initiative(
            title=request.form["title"],
            icon=request.form["icon"],
            description=request.form["description"]
        )
        db.session.add(initiative)
        db.session.commit()
        return redirect("/admin/initiatives")

    return render_template("admin/add_initiative.html")

@app.route("/admin/initiatives/edit/<int:id>", methods=["GET", "POST"])
def edit_initiative(id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))
    initiative = Initiative.query.get_or_404(id)

    if request.method == "POST":
        initiative.title = request.form["title"]
        initiative.icon = request.form["icon"]
        initiative.description = request.form["description"]
        db.session.commit()
        return redirect("/admin/initiatives")

    return render_template("admin/edit_initiative.html", initiative=initiative)


@app.route("/admin/initiatives/delete/<int:id>")
def delete_initiative_confirm(id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    initiative = Initiative.query.get_or_404(id)
    return render_template("admin/delete_initiative.html", initiative=initiative)


@app.route("/admin/initiatives/delete/<int:id>", methods=["POST"])
def delete_initiative(id):
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    initiative = Initiative.query.get_or_404(id)
    db.session.delete(initiative)
    db.session.commit()
    return redirect(url_for("admin_initiatives"))



@app.route("/admin/funds")
def admin_funds():
    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    funds = FundLedger.query.order_by(FundLedger.date.desc()).all()
    return render_template("admin/funds.html", funds=funds)


@app.route("/admin/funds/add", methods=["POST"])
def add_fund():
    entry = FundLedger(
        date=datetime.strptime(request.form["date"], "%Y-%m-%d"),
        description=request.form["description"],
        amount=int(request.form["amount"])
    )
    db.session.add(entry)
    db.session.commit()
    return redirect("/admin/funds")


@app.route("/admin/funds/edit/<int:id>", methods=["GET", "POST"])
def edit_fund(id):
    fund = FundLedger.query.get_or_404(id)

    if request.method == "POST":
        fund.date = datetime.strptime(request.form["date"], "%Y-%m-%d")
        fund.description = request.form["description"]
        fund.amount = int(request.form["amount"])
        db.session.commit()
        return redirect("/admin/funds")

    return render_template("admin/edit_fund.html", fund=fund)


@app.route("/admin/funds/delete/<int:id>", methods=["GET", "POST"])
def delete_fund(id):
    fund = FundLedger.query.get_or_404(id)

    if request.method == "POST":
        db.session.delete(fund)
        db.session.commit()
        return redirect("/admin/funds")

    return render_template("admin/delete_fund.html", fund=fund)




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
