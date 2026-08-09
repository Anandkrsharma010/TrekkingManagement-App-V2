import os
from flask import Flask, jsonify, request, send_from_directory, render_template
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity, get_jwt
from flask_cors import CORS
from flask_caching import Cache
import redis

from config import Config
from models import db, User, StaffProfile, Trek, Booking, Notification
from cel_tasks import celery_app, export_user_history_csv, monthly_activity_report, daily_reminder_job

app = Flask(__name__, static_folder='../frontend', static_url_path='')
app.config.from_object(Config)

# Initialize Extensions
db.init_app(app)
jwt = JWTManager(app)
CORS(app)

# Redis Cache setup
cache = Cache(app)

@app.after_request
def add_no_cache_headers(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '-1'
    return response

# Helper function to check role access
def get_current_user_obj():
    identity = get_jwt_identity()
    if not identity:
        return None
    user_id = identity.get('id') if isinstance(identity, dict) else identity
    return User.query.get(user_id)

def role_required(required_roles):
    def decorator(fn):
        @jwt_required()
        def wrapper(*args, **kwargs):
            claims = get_jwt()
            role = claims.get('role')
            if role not in required_roles:
                return jsonify({'error': 'Unauthorized access for your role'}), 403
            return fn(*args, **kwargs)
        wrapper.__name__ = fn.__name__
        return wrapper
    return decorator


# Initializer function for Programmatic DB Creation & Seed Data
def init_db():
    with app.app_context():
        db.create_all()
        
        # 1. Programmatic creation of Pre-existing Admin
        admin = User.query.filter_by(role='admin').first()
        if not admin:
            admin = User(
                email='admin@trek.com',
                role='admin',
                name='Super Administrator',
                contact='+1-800-TREK-ADM',
                status='active'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("[DB INIT] Admin user created programmatically: admin@trek.com / admin123")
            
        # 2. Seed Initial Staff Members if empty
        staff_count = User.query.filter_by(role='staff').count()
        if staff_count == 0:
            staff1 = User(email='alex.staff@trek.com', role='staff', name='Alex Rivers', contact='+1-555-0192', status='active')
            staff1.set_password('staff123')
            
            staff2 = User(email='sarah.guide@trek.com', role='staff', name='Sarah Jenkins', contact='+1-555-0843', status='active')
            staff2.set_password('staff123')
            
            db.session.add_all([staff1, staff2])
            db.session.commit()
            
            sp1 = StaffProfile(user_id=staff1.id, contact_details='Certified High Altitude Guide', expertise='Alpine & Rock Climbing', status='Assigned')
            sp2 = StaffProfile(user_id=staff2.id, contact_details='Wilderness First Responder', expertise='Forest & Valley Trails', status='Assigned')
            db.session.add_all([sp1, sp2])
            db.session.commit()
            print("[DB INIT] Seeded 2 Trek Staff members.")
            
        # 3. Seed Initial Sample Treks if empty
        trek_count = Trek.query.count()
        if trek_count == 0:
            staff_list = User.query.filter_by(role='staff').all()
            s1_id = staff_list[0].id if len(staff_list) > 0 else None
            s2_id = staff_list[1].id if len(staff_list) > 1 else None
            
            t1 = Trek(
                name='Himalayan Roopkund Summit',
                location='Uttarakhand, India',
                difficulty='Hard',
                duration=7,
                total_slots=15,
                available_slots=12,
                price=14500.0,
                assigned_staff_id=s1_id,
                status='Open',
                start_date='2026-09-10',
                end_date='2026-09-17',
                description='Glacial lake trek surrounded by rock-strewn glaciers and snow-clad peak views.'
            )
            t2 = Trek(
                name='Valley of Flowers Explorer',
                location='Chamoli, Uttarakhand',
                difficulty='Easy',
                duration=4,
                total_slots=25,
                available_slots=20,
                price=8200.0,
                assigned_staff_id=s2_id,
                status='Open',
                start_date='2026-08-25',
                end_date='2026-08-29',
                description='Stunning UNESCO World Heritage Site filled with endemic alpine flowers and flora.'
            )
            t3 = Trek(
                name='Kedarkantha Winter Snow Trek',
                location='Govind Pashu Vihar',
                difficulty='Moderate',
                duration=5,
                total_slots=20,
                available_slots=15,
                price=9800.0,
                assigned_staff_id=s1_id,
                status='Open',
                start_date='2026-10-01',
                end_date='2026-10-06',
                description='Classic winter trek offering 360-degree views of famous Himalayan peaks.'
            )
            db.session.add_all([t1, t2, t3])
            db.session.commit()
            print("[DB INIT] Seeded initial trekking routes.")
            
        # 4. Seed Initial Sample User (Trekker)
        user_count = User.query.filter_by(role='user').count()
        if user_count == 0:
            demo_user = User(email='trekker@gmail.com', role='user', name='John Wanderer', contact='+1-999-8888', status='active')
            demo_user.set_password('user123')
            db.session.add(demo_user)
            db.session.commit()
            
            # Create a sample booking
            first_trek = Trek.query.first()
            if first_trek:
                b = Booking(
                    user_id=demo_user.id,
                    trek_id=first_trek.id,
                    status='Booked',
                    payment_status='Paid',
                    slots_booked=1,
                    total_price=first_trek.price
                )
                db.session.add(b)
                db.session.commit()
            print("[DB INIT] Seeded sample Trekker user: trekker@gmail.com / user123")


# Static Frontend Routing
@app.route('/')
def index():
    return send_from_directory('../frontend', 'index.html')


# ----------------------------------------------------
# AUTHENTICATION ENDPOINTS
# ----------------------------------------------------
@app.route('/api/auth/register', methods=['POST'])
def register():
    """Trekker user self-registration."""
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    name = data.get('name', '').strip()
    contact = data.get('contact', '').strip()
    
    if not email or not password or not name:
        return jsonify({'error': 'Email, password, and name are required'}), 400
        
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'User with this email already exists'}), 400
        
    user = User(email=email, role='user', name=name, contact=contact, status='active')
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    
    access_token = create_access_token(
        identity={'id': user.id, 'email': user.email},
        additional_claims={'role': 'user'}
    )
    return jsonify({
        'message': 'Registration successful',
        'token': access_token,
        'user': user.to_dict()
    }), 201


@app.route('/api/auth/login', methods=['POST'])
def login():
    """Unified login for Admin, Staff, and Users (Trekkers)."""
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
        
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid email or password'}), 401
        
    if user.status != 'active':
        return jsonify({'error': f'Your account is currently {user.status}. Access denied.'}), 403
        
    access_token = create_access_token(
        identity={'id': user.id, 'email': user.email},
        additional_claims={'role': user.role}
    )
    return jsonify({
        'message': 'Login successful',
        'token': access_token,
        'user': user.to_dict()
    }), 200


@app.route('/api/auth/me', methods=['GET'])
@jwt_required()
def get_current_user():
    user = get_current_user_obj()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify({'user': user.to_dict()}), 200


@app.route('/api/auth/logout', methods=['POST'])
@jwt_required()
def logout():
    """Logout endpoint for all roles (Admin, Staff, Trekker)."""
    user = get_current_user_obj()
    user_name = user.name if user else 'User'
    role = user.role.upper() if user else 'USER'
    return jsonify({'message': f'{role} ({user_name}) logged out successfully'}), 200


@app.route('/api/auth/profile', methods=['PUT'])
@jwt_required()
def update_profile():
    user = get_current_user_obj()
    if not user:
        return jsonify({'error': 'User not found'}), 404
        
    data = request.get_json() or {}
    user.name = data.get('name', user.name).strip()
    user.contact = data.get('contact', user.contact).strip()
    
    if data.get('password'):
        user.set_password(data.get('password'))
        
    db.session.commit()
    return jsonify({'message': 'Profile updated successfully', 'user': user.to_dict()}), 200


# ----------------------------------------------------
# ADMIN ENDPOINTS
# ----------------------------------------------------
@app.route('/api/admin/stats', methods=['GET'])
@role_required(['admin'])
def admin_stats():
    total_treks = Trek.query.count()
    total_users = User.query.filter_by(role='user').count()
    total_staff = User.query.filter_by(role='staff').count()
    total_bookings = Booking.query.count()
    
    bookings = Booking.query.all()
    total_revenue = sum(b.total_price for b in bookings if b.status == 'Booked')
    
    # Difficulty Breakdown for Analytics Charts
    easy_count = Trek.query.filter_by(difficulty='Easy').count()
    mod_count = Trek.query.filter_by(difficulty='Moderate').count()
    hard_count = Trek.query.filter_by(difficulty='Hard').count()
    
    # Bookings Per Trek
    treks = Trek.query.all()
    trek_labels = [t.name for t in treks]
    trek_booking_counts = [len(t.bookings) for t in treks]
    
    return jsonify({
        'stats': {
            'total_treks': total_treks,
            'total_users': total_users,
            'total_staff': total_staff,
            'total_bookings': total_bookings,
            'total_revenue': total_revenue
        },
        'charts': {
            'difficulty': {'Easy': easy_count, 'Moderate': mod_count, 'Hard': hard_count},
            'trek_bookings': {'labels': trek_labels, 'counts': trek_booking_counts}
        }
    }), 200


@app.route('/api/admin/users', methods=['GET'])
@role_required(['admin'])
def admin_list_users():
    search_q = request.args.get('search', '').strip().lower()
    role_filter = request.args.get('role', '')
    
    query = User.query
    if role_filter:
        query = query.filter_by(role=role_filter)
        
    users = query.all()
    result = []
    for u in users:
        d = u.to_dict()
        if search_q:
            if search_q not in u.name.lower() and search_q not in u.email.lower():
                continue
        result.append(d)
    return jsonify({'users': result}), 200


@app.route('/api/admin/users/<int:user_id>/status', methods=['PUT'])
@role_required(['admin'])
def update_user_status(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
        
    if user.role == 'admin':
        return jsonify({'error': 'Cannot alter Super Admin status'}), 400
        
    data = request.get_json() or {}
    new_status = data.get('status') # 'active', 'blacklisted', 'deactivated'
    if new_status in ['active', 'blacklisted', 'deactivated']:
        user.status = new_status
        db.session.commit()
        return jsonify({'message': f'User status updated to {new_status}', 'user': user.to_dict()}), 200
    return jsonify({'error': 'Invalid status'}), 400


@app.route('/api/admin/staff', methods=['POST'])
@role_required(['admin'])
def create_staff():
    data = request.get_json() or {}
    email = data.get('email', '').strip().lower()
    password = data.get('password', 'staff123')
    name = data.get('name', '').strip()
    contact = data.get('contact', '').strip()
    expertise = data.get('expertise', 'General Trekking').strip()
    
    if not email or not name:
        return jsonify({'error': 'Email and Name are required'}), 400
        
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'User with this email already exists'}), 400
        
    staff_user = User(email=email, role='staff', name=name, contact=contact, status='active')
    staff_user.set_password(password)
    db.session.add(staff_user)
    db.session.commit()
    
    profile = StaffProfile(user_id=staff_user.id, contact_details=contact, expertise=expertise, status='Available')
    db.session.add(profile)
    db.session.commit()
    
    return jsonify({'message': 'Trek Staff created successfully', 'staff': staff_user.to_dict()}), 201


@app.route('/api/admin/treks', methods=['POST'])
@role_required(['admin'])
def create_trek():
    data = request.get_json() or {}
    name = data.get('name', '').strip()
    location = data.get('location', '').strip()
    difficulty = data.get('difficulty', 'Moderate')
    duration = int(data.get('duration', 1))
    total_slots = int(data.get('total_slots', 20))
    price = float(data.get('price', 1000.0))
    start_date = data.get('start_date', '')
    end_date = data.get('end_date', '')
    description = data.get('description', '')
    assigned_staff_id = data.get('assigned_staff_id')
    status = data.get('status', 'Open')
    
    if not name or not location or not start_date or not end_date:
        return jsonify({'error': 'Name, location, start date, and end date are required'}), 400
        
    trek = Trek(
        name=name,
        location=location,
        difficulty=difficulty,
        duration=duration,
        total_slots=total_slots,
        available_slots=total_slots,
        price=price,
        start_date=start_date,
        end_date=end_date,
        description=description,
        assigned_staff_id=assigned_staff_id if assigned_staff_id else None,
        status=status
    )
    db.session.add(trek)
    db.session.commit()
    
    # Invalidate Redis Treks Cache
    try:
        cache.delete('open_treks_list')
    except Exception as e:
        print("[CACHE CLEAR WARN]", e)
        
    return jsonify({'message': 'Trek created successfully', 'trek': trek.to_dict()}), 201


@app.route('/api/admin/treks/<int:trek_id>', methods=['PUT', 'DELETE'])
@role_required(['admin'])
def manage_trek(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
        
    if request.method == 'DELETE':
        db.session.delete(trek)
        db.session.commit()
        try:
            cache.delete('open_treks_list')
        except Exception:
            pass
        return jsonify({'message': 'Trek removed successfully'}), 200
        
    # PUT: Update trek details / staff assignment
    data = request.get_json() or {}
    trek.name = data.get('name', trek.name).strip()
    trek.location = data.get('location', trek.location).strip()
    trek.difficulty = data.get('difficulty', trek.difficulty)
    trek.duration = int(data.get('duration', trek.duration))
    
    if 'total_slots' in data:
        diff = int(data['total_slots']) - trek.total_slots
        trek.total_slots = int(data['total_slots'])
        trek.available_slots = max(0, trek.available_slots + diff)
        
    trek.price = float(data.get('price', trek.price))
    trek.start_date = data.get('start_date', trek.start_date)
    trek.end_date = data.get('end_date', trek.end_date)
    trek.description = data.get('description', trek.description)
    trek.status = data.get('status', trek.status)
    
    if 'assigned_staff_id' in data:
        staff_id = data['assigned_staff_id']
        trek.assigned_staff_id = int(staff_id) if staff_id else None
        
    db.session.commit()
    try:
        cache.delete('open_treks_list')
    except Exception:
        pass
    return jsonify({'message': 'Trek updated successfully', 'trek': trek.to_dict()}), 200


@app.route('/api/admin/bookings', methods=['GET'])
@role_required(['admin'])
def admin_all_bookings():
    bookings = Booking.query.order_by(Booking.booking_date.desc()).all()
    return jsonify({'bookings': [b.to_dict() for b in bookings]}), 200


@app.route('/api/admin/trigger-monthly-report', methods=['POST'])
@role_required(['admin'])
def trigger_monthly_report():
    """Trigger Celery monthly activity report job."""
    try:
        task = monthly_activity_report.delay()
        return jsonify({'message': 'Monthly activity report job queued in Celery', 'task_id': task.id}), 202
    except Exception as e:
        # Fallback to synchronous run if Celery worker is offline
        res = monthly_activity_report()
        return jsonify({'message': 'Monthly activity report generated synchronously', 'result': res}), 200


@app.route('/api/admin/trigger-daily-reminders', methods=['POST'])
@role_required(['admin'])
def trigger_daily_reminders():
    """Trigger Celery daily reminders job."""
    try:
        task = daily_reminder_job.delay()
        return jsonify({'message': 'Daily reminders job queued in Celery', 'task_id': task.id}), 202
    except Exception as e:
        res = daily_reminder_job()
        return jsonify({'message': 'Daily reminders job executed synchronously', 'result': res}), 200


# ----------------------------------------------------
# TREK STAFF ENDPOINTS
# ----------------------------------------------------
@app.route('/api/staff/treks', methods=['GET'])
@role_required(['staff', 'admin'])
def get_staff_treks():
    user = get_current_user_obj()
    if user.role == 'admin':
        treks = Trek.query.all()
    else:
        treks = Trek.query.filter_by(assigned_staff_id=user.id).all()
        
    result = []
    for t in treks:
        d = t.to_dict()
        d['registered_users_count'] = len(t.bookings)
        result.append(d)
    return jsonify({'treks': result}), 200


@app.route('/api/staff/treks/<int:trek_id>/participants', methods=['GET'])
@role_required(['staff', 'admin'])
def get_trek_participants(trek_id):
    user = get_current_user_obj()
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
        
    if user.role != 'admin' and trek.assigned_staff_id != user.id:
        return jsonify({'error': 'You are not assigned to manage this trek'}), 403
        
    bookings = Booking.query.filter_by(trek_id=trek_id).all()
    participants = []
    for b in bookings:
        participants.append({
            'booking_id': b.id,
            'user_id': b.user_id,
            'name': b.user.name if b.user else 'Unknown',
            'email': b.user.email if b.user else '',
            'contact': b.user.contact if b.user else '',
            'status': b.status,
            'slots_booked': b.slots_booked,
            'booking_date': b.booking_date.strftime('%Y-%m-%d %H:%M:%S') if b.booking_date else ''
        })
    return jsonify({'trek': trek.to_dict(), 'participants': participants}), 200


@app.route('/api/staff/treks/<int:trek_id>/status', methods=['PUT'])
@role_required(['staff', 'admin'])
def update_trek_status_by_staff(trek_id):
    user = get_current_user_obj()
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
        
    if user.role != 'admin' and trek.assigned_staff_id != user.id:
        return jsonify({'error': 'Only assigned staff can update trek details'}), 403
        
    data = request.get_json() or {}
    if 'available_slots' in data:
        trek.available_slots = int(data['available_slots'])
    if 'status' in data:
        trek.status = data['status'] # 'Open', 'Closed', 'Completed', 'Approved'
        
    db.session.commit()
    try:
        cache.delete('open_treks_list')
    except Exception:
        pass
    return jsonify({'message': 'Trek updated successfully by staff', 'trek': trek.to_dict()}), 200


@app.route('/api/staff/bookings/<int:booking_id>/manage', methods=['POST'])
@role_required(['staff', 'admin'])
def manage_participant_booking(booking_id):
    """Staff endpoint to manage/cancel participant booking status."""
    user = get_current_user_obj()
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'error': 'Booking not found'}), 404
        
    trek = Trek.query.get(booking.trek_id)
    if user.role != 'admin' and trek.assigned_staff_id != user.id:
        return jsonify({'error': 'Unauthorized to manage participants for this trek'}), 403
        
    data = request.get_json() or {}
    new_status = data.get('status', 'Cancelled')
    
    if new_status == 'Cancelled' and booking.status != 'Cancelled':
        # Refund slots back to trek
        trek.available_slots += booking.slots_booked
        booking.status = 'Cancelled'
    else:
        booking.status = new_status
        
    db.session.commit()
    try:
        cache.delete('open_treks_list')
    except Exception:
        pass
    return jsonify({'message': f'Participant status updated to {new_status}'}), 200


# ----------------------------------------------------
# TREKKER (USER) ENDPOINTS
# ----------------------------------------------------
@app.route('/api/treks', methods=['GET'])

def list_public_treks():
    """List approved/open treks. Cached with Redis for performance!"""
    search_q = request.args.get('search', '').strip().lower()
    difficulty = request.args.get('difficulty', '')
    location = request.args.get('location', '').strip().lower()
    max_price = request.args.get('max_price', type=float)
    
    # Check Cache first if no specific filters
    if not any([search_q, difficulty, location, max_price]):
        cached = cache.get('open_treks_list')
        if cached:
            return jsonify({'treks': cached, 'cached': True}), 200

    query = Trek.query.filter(Trek.status.in_(['Open', 'Approved']))
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
        
    treks = query.all()
    result = []
    for t in treks:
        d = t.to_dict()
        if search_q and (search_q not in t.name.lower() and search_q not in t.location.lower()):
            continue
        if location and location not in t.location.lower():
            continue
        if max_price and t.price > max_price:
            continue
        result.append(d)
        
    if not any([search_q, difficulty, location, max_price]):
        cache.set('open_treks_list', result, timeout=120)
        
    return jsonify({'treks': result, 'cached': False}), 200


@app.route('/api/treks/<int:trek_id>', methods=['GET'])
def get_trek_details(trek_id):
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
    return jsonify({'trek': trek.to_dict()}), 200


@app.route('/api/treks/<int:trek_id>/book', methods=['POST'])
@role_required(['user', 'staff', 'admin'])
def book_trek(trek_id):
    """Book a trek with slot checks, open status verification, and duplicate prevention."""
    user = get_current_user_obj()
    if user.status != 'active':
        return jsonify({'error': 'Your account is deactivated or blacklisted. Booking denied.'}), 403
        
    trek = Trek.query.get(trek_id)
    if not trek:
        return jsonify({'error': 'Trek not found'}), 404
        
    # Check 1: Trek must be Open
    if trek.status != 'Open':
        return jsonify({'error': f'Trek is currently {trek.status}. Booking is only allowed when status is Open.'}), 400
        
    data = request.get_json() or {}
    slots_requested = int(data.get('slots', 1))
    
    # Check 2: Available slots check (prevent overbooking)
    if trek.available_slots < slots_requested:
        return jsonify({'error': f'Not enough slots available! Only {trek.available_slots} slots remaining.'}), 400
        
    # Check 3: Duplicate booking check for same trek
    existing_booking = Booking.query.filter_by(user_id=user.id, trek_id=trek.id, status='Booked').first()
    if existing_booking:
        return jsonify({'error': 'You have already booked this trek!'}), 400
        
    total_price = trek.price * slots_requested
    booking = Booking(
        user_id=user.id,
        trek_id=trek.id,
        status='Booked',
        payment_status='Paid',
        slots_booked=slots_requested,
        total_price=total_price
    )
    
    # Deduct slots
    trek.available_slots -= slots_requested
    if trek.available_slots == 0:
        trek.status = 'Closed'
        
    # Notification for user
    notif = Notification(user_id=user.id, message=f"Successfully booked {slots_requested} slot(s) for '{trek.name}' starting on {trek.start_date}.")
    db.session.add(notif)
    db.session.add(booking)
    db.session.commit()
    
    try:
        cache.delete('open_treks_list')
    except Exception:
        pass
        
    return jsonify({
        'message': 'Trek booked successfully!',
        'booking': booking.to_dict()
    }), 201


@app.route('/api/user/bookings', methods=['GET'])
@role_required(['user', 'admin'])
def user_bookings():
    user = get_current_user_obj()
    bookings = Booking.query.filter_by(user_id=user.id).order_by(Booking.booking_date.desc()).all()
    return jsonify({'bookings': [b.to_dict() for b in bookings]}), 200


@app.route('/api/user/bookings/<int:booking_id>/cancel', methods=['POST'])
@role_required(['user', 'admin'])
def cancel_booking(booking_id):
    user = get_current_user_obj()
    booking = Booking.query.get(booking_id)
    if not booking:
        return jsonify({'error': 'Booking record not found'}), 404
        
    if booking.user_id != user.id and user.role != 'admin':
        return jsonify({'error': 'Unauthorized to cancel this booking'}), 403
        
    if booking.status == 'Cancelled':
        return jsonify({'error': 'Booking is already cancelled'}), 400
        
    booking.status = 'Cancelled'
    # Restore slots to trek
    if booking.trek:
        booking.trek.available_slots += booking.slots_booked
        if booking.trek.status == 'Closed' and booking.trek.available_slots > 0:
            booking.trek.status = 'Open'
            
    notif = Notification(user_id=booking.user_id, message=f"Your booking for '{booking.trek.name}' has been cancelled.")
    db.session.add(notif)
    db.session.commit()
    
    try:
        cache.delete('open_treks_list')
    except Exception:
        pass
        
    return jsonify({'message': 'Booking cancelled successfully', 'booking': booking.to_dict()}), 200


@app.route('/api/user/export-history', methods=['POST'])
@role_required(['user', 'admin'])
def trigger_user_export():
    """Trigger user async CSV export job using Celery."""
    user = get_current_user_obj()
    try:
        task = export_user_history_csv.delay(user.id)
        return jsonify({'message': 'Export job initiated. You will receive a notification when ready.', 'task_id': task.id}), 202
    except Exception as e:
        # Fallback to synchronous run if Celery worker is not active
        res = export_user_history_csv(user.id)
        return jsonify({'message': 'Export generated synchronously', 'result': res}), 200


@app.route('/api/user/notifications', methods=['GET'])
@jwt_required()
def user_notifications():
    user = get_current_user_obj()
    notifs = Notification.query.filter_by(user_id=user.id).order_by(Notification.created_at.desc()).all()
    return jsonify({'notifications': [n.to_dict() for n in notifs]}), 200


@app.route('/api/exports/download/<filename>', methods=['GET'])
def download_export(filename):
    return send_from_directory(Config.EXPORT_DIR, filename, as_attachment=True)


if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
