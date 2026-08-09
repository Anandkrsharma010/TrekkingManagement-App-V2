import os
import csv
from datetime import datetime
from celery import Celery
from config import Config

def make_celery():
    """Initializes and returns a configured Celery app instance."""
    cel = Celery(
        'trek_tasks',
        broker=Config.CELERY_BROKER_URL,
        backend=Config.CELERY_RESULT_BACKEND
    )
    cel.conf.update(
        timezone='UTC',
        enable_utc=True,
        task_serializer='json',
        result_serializer='json',
        accept_content=['json']
    )
    return cel

celery_app = make_celery()

@celery_app.task(name='tasks.export_user_history_csv')
def export_user_history_csv(user_id):
    """
    Celery Async Task:
    Generates a CSV file containing user booking history and saves it in exports/ directory.
    """
    from app import app
    from models import db, User, Booking, Notification

    with app.app_context():
        user = User.query.get(user_id)
        if not user:
            return {'status': 'Error', 'message': 'User not found'}

        bookings = Booking.query.filter_by(user_id=user_id).all()
        
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f"booking_history_user_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        filepath = os.path.join(Config.EXPORT_DIR, filename)

        headers = ['Booking ID', 'Trek Name', 'Location', 'Start Date', 'End Date', 'Slots Booked', 'Total Price', 'Status', 'Booking Date']
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for b in bookings:
                writer.writerow([
                    b.id,
                    b.trek.name if b.trek else 'N/A',
                    b.trek.location if b.trek else 'N/A',
                    b.trek.start_date if b.trek else 'N/A',
                    b.trek.end_date if b.trek else 'N/A',
                    b.slots_booked,
                    b.total_price,
                    b.status,
                    b.booking_date.strftime('%Y-%m-%d %H:%M:%S')
                ])

        # Send notification to user upon task completion
        notif = Notification(
            user_id=user_id,
            message=f"Your booking history export is ready! Saved to server as {filename}"
        )
        db.session.add(notif)
        db.session.commit()

        return {
            'status': 'Success',
            'filename': filename,
            'filepath': filepath,
            'message': f"Exported {len(bookings)} bookings for {user.name}"
        }


@celery_app.task(name='tasks.monthly_activity_report')
def monthly_activity_report():
    """
    Celery Scheduled Task:
    Generates a monthly activity HTML report summarizing system performance, total revenue, and bookings.
    """
    from app import app
    from models import Trek, Booking, User

    with app.app_context():
        current_month = datetime.now().strftime('%B %Y')
        total_treks = Trek.query.count()
        total_users = User.query.filter_by(role='user').count()
        total_bookings = Booking.query.count()
        
        revenue_query = Booking.query.filter_by(status='Booked').all()
        total_revenue = sum(b.total_price for b in revenue_query)

        treks = Trek.query.all()
        
        os.makedirs(Config.EXPORT_DIR, exist_ok=True)
        filename = f"monthly_report_{datetime.now().strftime('%Y_%m')}.html"
        filepath = os.path.join(Config.EXPORT_DIR, filename)

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>TMA Monthly Activity Report - {current_month}</title>
            <style>
                body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 40px; color: #1e293b; background: #f8fafc; }}
                .container {{ max-width: 850px; margin: auto; background: white; padding: 35px; border-radius: 12px; box-shadow: 0 10px 25px rgba(0,0,0,0.08); }}
                h1 {{ color: #0f766e; border-bottom: 3px solid #14b8a6; padding-bottom: 12px; font-size: 26px; }}
                .stat-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 15px; margin: 25px 0; }}
                .card {{ background: #f1f5f9; padding: 18px; border-radius: 8px; text-align: center; border-left: 4px solid #0f766e; }}
                .card h3 {{ margin: 0; color: #64748b; font-size: 13px; text-transform: uppercase; letter-spacing: 0.5px; }}
                .card p {{ margin: 8px 0 0; font-size: 24px; font-weight: bold; color: #0f766e; }}
                table {{ width: 100%; border-collapse: collapse; margin-top: 25px; font-size: 14px; }}
                th, td {{ padding: 12px 15px; border: 1px solid #e2e8f0; text-align: left; }}
                th {{ background-color: #0f766e; color: white; text-transform: uppercase; font-size: 12px; letter-spacing: 0.5px; }}
                tr:nth-child(even) {{ background-color: #f8fafc; }}
                .badge {{ background-color: #10b981; color: white; padding: 4px 8px; border-radius: 12px; font-size: 12px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <h1>Trekking Management Application - Monthly Performance Report</h1>
                <p style="color: #64748b; font-size: 15px;">Report Generated: <strong>{current_month}</strong></p>
                
                <div class="stat-grid">
                    <div class="card">
                        <h3>Total Treks</h3>
                        <p>{total_treks}</p>
                    </div>
                    <div class="card">
                        <h3>Total Trekkers</h3>
                        <p>{total_users}</p>
                    </div>
                    <div class="card">
                        <h3>Total Bookings</h3>
                        <p>{total_bookings}</p>
                    </div>
                    <div class="card">
                        <h3>Total Revenue</h3>
                        <p>₹{total_revenue:,.2f}</p>
                    </div>
                </div>

                <h3 style="margin-top: 30px; color: #334155;">Active Trek Routes Summary</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Trek Name</th>
                            <th>Location</th>
                            <th>Difficulty</th>
                            <th>Price (₹)</th>
                            <th>Available / Total Slots</th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
        """

        for t in treks:
            html_content += f"""
                        <tr>
                            <td><strong>{t.name}</strong></td>
                            <td>{t.location}</td>
                            <td>{t.difficulty}</td>
                            <td>₹{t.price}</td>
                            <td>{t.available_slots} / {t.total_slots}</td>
                            <td><span class="badge">{t.status}</span></td>
                        </tr>
            """

        html_content += """
                    </tbody>
                </table>
                
                <div style="margin-top: 40px; border-top: 1px solid #e2e8f0; padding-top: 15px; font-size: 12px; color: #94a3b8; text-align: center;">
                    System generated monthly automated report via Celery & Redis.
                </div>
            </div>
        </body>
        </html>
        """

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html_content)

        return {'status': 'Success', 'report_file': filepath}


@celery_app.task(name='tasks.daily_reminder_job')
def daily_reminder_job():
    """
    Celery Scheduled Task:
    Daily check for pending user activities, upcoming treks, and staff assignments.
    """
    from app import app
    from models import db, User, Booking, Notification

    with app.app_context():
        # Identify active trekkers with confirmed bookings
        active_bookings = Booking.query.filter_by(status='Booked').all()
        reminder_count = 0

        for b in active_bookings:
            if b.user:
                msg = f"Reminder: Your upcoming trek '{b.trek.name}' is scheduled for {b.trek.start_date}. Please reach the basecamp on time!"
                notif = Notification(user_id=b.user_id, message=msg)
                db.session.add(notif)
                reminder_count += 1

        db.session.commit()
        return {'status': 'Success', 'reminders_sent': reminder_count}
