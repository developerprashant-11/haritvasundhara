from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Member(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(120))
    interest = db.Column(db.String(120))
    joined_on = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Member {self.name}>"
    


class Admin(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)

    failed_attempts = db.Column(db.Integer, default=0)
    lock_until = db.Column(db.DateTime, nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        self.failed_attempts = 0
        self.lock_until = None

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def is_locked(self):
        if self.lock_until and datetime.utcnow() < self.lock_until:
            return True
        return False



class ImpactStats(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    trees_planted = db.Column(db.Integer, default=0)
    plastic_collected = db.Column(db.Integer, default=0)
    active_volunteers = db.Column(db.Integer, default=0)
    funds_utilised = db.Column(db.Integer, default=0)

    updated_on = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(120), nullable=False)
    date = db.Column(db.Date, nullable=False)
    location = db.Column(db.String(200), nullable=False)

    metric_label = db.Column(db.String(100))  
    metric_value = db.Column(db.String(50))

    description = db.Column(db.Text, nullable=False)

    created_on = db.Column(db.DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<Activity {self.title}>"
    

class Initiative(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(120), nullable=False)
    icon = db.Column(db.String(10), nullable=True)   # emoji
    description = db.Column(db.Text, nullable=False)

    is_active = db.Column(db.Boolean, default=True)
    created_on = db.Column(db.DateTime, default=datetime.utcnow)


class FundLedger(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow)
    description = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Integer, nullable=False)  # +ve = received, -ve = spent

