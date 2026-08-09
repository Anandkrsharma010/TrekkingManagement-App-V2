# Trekking Management Application (TMA V2)

A full-stack, responsive web application for managing trekking activities across **Admins**, **Trek Staff**, and **Trekkers (Users)**. Built for **IIT Madras MAD2 Course Project Submission**.

---

## 🌟 Tech Stack & Mandatory Frameworks
- **Backend API**: Flask 3.0 (RESTful API)
- **Database**: SQLite (SQLAlchemy ORM, database and models created programmatically)
- **Authentication**: JWT Token-Based Authentication (`Flask-JWT-Extended`)
- **Cache**: Redis (`Flask-Caching` for API performance optimization)
- **Async Batch Jobs**: Celery + Redis Broker (Daily reminders, Monthly HTML report, User CSV export)
- **Frontend UI**: Vue.js 3 + Bootstrap 5 + Chart.js (Single Responsive UI across Mobile & Desktop)

---

## 🚀 Features by Role

### 👑 Super Admin
- **Pre-existing Superuser**: Programmatically created upon database setup (`admin@trek.com` / `admin123`).
- **Dashboard Analytics**: Real-time stats (Total Treks, Registered Trekkers, Staff Members, Revenue) & Chart.js charts.
- **Route Management**: Create, update, assign staff, and remove trek routes.
- **User & Staff Control**: Search users/staff, blacklist or deactivate accounts.
- **Celery Batch Controls**: Manually or schedule-trigger Monthly HTML activity reports & daily reminder notifications.

### 🛡️ Trek Staff
- **Login Access**: Created by Admin.
- **Assigned Treks**: View assigned trekking routes.
- **Trek Management**: Update available slots, toggle status (`Open`, `Closed`, `Completed`).
- **Participant Roster**: View registered trekkers and their contact information.

### 🥾 Trekker (User)
- **Self-Registration & Profile**: Register, login, update contact details.
- **Explore & Search Treks**: Search and filter by difficulty (`Easy`, `Moderate`, `Hard`), location, duration, and maximum price with Redis caching.
- **Overbooking Prevention**: Restricts bookings if slots are full or trek is closed. Prevents duplicate bookings for the same trek.
- **Booking Management**: View active bookings and cancel bookings (restores available slots).
- **Async CSV Export**: Export personal trekking history as CSV via background Celery job.

---

## 📁 Project Directory Structure
```
Trekking Management App V2/
├── backend/
│   ├── app.py            # Main Flask REST API & static server
│   ├── models.py         # SQLAlchemy Models (User, Trek, Booking, StaffProfile, Notification)
│   ├── cel_tasks.py      # Celery task definitions (Daily reminder, Monthly report, User CSV export)
│   ├── config.py         # Application configuration settings
│   └── database.db       # Programmatically created SQLite Database
├── frontend/
│   └── index.html        # Single responsive Vue 3 + Bootstrap 5 UI
├── exports/              # Generated CSV & HTML activity reports
├── requirements.txt      # Python package dependencies
├── run.sh                # Executable startup shell script
├── README.md             # Project documentation
└── project_report.md     # 5-Page College Project Report
```

---

## ⚡ How to Run

1. **Clone or Navigate to Project Directory**:
   ```bash
   cd "Trekking Management App V2"
   ```

2. **Make `run.sh` Executable and Run**:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```

3. **Access Application**:
   Open browser at `http://localhost:5000`

---

## 🔑 Pre-Configured Credentials
- **Admin**: `admin@trek.com` / `admin123`
- **Staff**: `alex.staff@trek.com` / `staff123`
- **Trekker**: `trekker@gmail.com` / `user123`
