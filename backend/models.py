from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

db = SQLAlchemy()

# ----------------------------------------------------
# Unified User Model (Admin, Staff, Trekker)
# ----------------------------------------------------
class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='user')  # Roles: 'admin', 'staff', 'user'
    name = db.Column(db.String(100), nullable=False)
    contact = db.Column(db.String(20), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='active')  # Status: 'active', 'blacklisted', 'deactivated'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    staff_profile = db.relationship('StaffProfile', backref='user', uselist=False, cascade='all, delete-orphan')
    bookings = db.relationship('Booking', backref='user', lazy=True)
    assigned_treks = db.relationship('Trek', backref='assigned_staff', foreign_keys='Trek.assigned_staff_id', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'role': self.role,
            'name': self.name,
            'contact': self.contact or '',
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else ''
        }


# ----------------------------------------------------
# Staff Profile Details Model
# ----------------------------------------------------
class StaffProfile(db.Model):
    __tablename__ = 'staff_profiles'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    contact_details = db.Column(db.String(200), nullable=True)
    expertise = db.Column(db.String(100), nullable=True, default='Trek Leader')
    status = db.Column(db.String(50), nullable=False, default='Available')  # 'Available', 'Assigned', 'On Leave'

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'contact_details': self.contact_details or '',
            'expertise': self.expertise or 'Trek Leader',
            'status': self.status
        }


# ----------------------------------------------------
# Trekking Event & Route Model
# ----------------------------------------------------
class Trek(db.Model):
    __tablename__ = 'treks'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    location = db.Column(db.String(120), nullable=False)
    difficulty = db.Column(db.String(20), nullable=False, default='Moderate')  # 'Easy', 'Moderate', 'Hard'
    duration = db.Column(db.Integer, nullable=False, default=1)  # Duration in days
    total_slots = db.Column(db.Integer, nullable=False, default=20)
    available_slots = db.Column(db.Integer, nullable=False, default=20)
    price = db.Column(db.Float, nullable=False, default=1000.0)
    assigned_staff_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    status = db.Column(db.String(20), nullable=False, default='Open')  # 'Pending', 'Approved', 'Open', 'Closed', 'Completed'
    start_date = db.Column(db.String(20), nullable=False)  # YYYY-MM-DD
    end_date = db.Column(db.String(20), nullable=False)    # YYYY-MM-DD
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    bookings = db.relationship('Booking', backref='trek', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        staff_name = self.assigned_staff.name if self.assigned_staff else 'Unassigned'
        return {
            'id': self.id,
            'name': self.name,
            'location': self.location,
            'difficulty': self.difficulty,
            'duration': self.duration,
            'total_slots': self.total_slots,
            'available_slots': self.available_slots,
            'price': self.price,
            'assigned_staff_id': self.assigned_staff_id,
            'assigned_staff_name': staff_name,
            'status': self.status,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'description': self.description or '',
            'created_at': self.created_at.strftime('%Y-%m-%d') if self.created_at else ''
        }


# ----------------------------------------------------
# Trek Booking Registration Model
# ----------------------------------------------------
class Booking(db.Model):
    __tablename__ = 'bookings'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    trek_id = db.Column(db.Integer, db.ForeignKey('treks.id'), nullable=False)
    booking_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), nullable=False, default='Booked')  # 'Booked', 'Cancelled', 'Completed'
    payment_status = db.Column(db.String(20), nullable=False, default='Paid')  # 'Paid', 'Pending'
    slots_booked = db.Column(db.Integer, nullable=False, default=1)
    total_price = db.Column(db.Float, nullable=False, default=0.0)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'user_name': self.user.name if self.user else '',
            'user_email': self.user.email if self.user else '',
            'trek_id': self.trek_id,
            'trek_name': self.trek.name if self.trek else '',
            'location': self.trek.location if self.trek else '',
            'start_date': self.trek.start_date if self.trek else '',
            'end_date': self.trek.end_date if self.trek else '',
            'booking_date': self.booking_date.strftime('%Y-%m-%d %H:%M:%S') if self.booking_date else '',
            'status': self.status,
            'payment_status': self.payment_status,
            'slots_booked': self.slots_booked,
            'total_price': self.total_price
        }


# ----------------------------------------------------
# User Notifications Model
# ----------------------------------------------------
class Notification(db.Model):
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_read = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'message': self.message,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S'),
            'is_read': self.is_read
        }
