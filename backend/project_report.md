# TREKKING MANAGEMENT APPLICATION (TMA V2)
## Modern Application Development II (MAD2) - Final Project Report

---

### 1. STUDENT & PROJECT DETAILS
- **Project Title:** Trekking Management Application (TMA V2)
- **Course:** Modern Application Development II (MAD2)
- **Submission Date:** August 2026
- **Architecture:** Decoupled Flask RESTful API + Vue.js 3 Single Page Application (SPA)
- **Video Presentation Drive Link:** `https://drive.google.com/file/d/your-presentation-video-link/view?usp=sharing`

---

### 2. PROBLEM STATEMENT & APPROACH
Adventure organizations encounter operational bottlenecks when relying on manual spreadsheets or phone calls to manage trekking routes, slot allocations, trekker registrations, staff assignments, and activity reports.

#### Problem Approach & Solution Architecture:
To solve this, **TMA V2** was built as a multi-role, responsive web application supporting three distinct access levels:
1. **Super Admin (Pre-existing Superuser):** Oversees system health, creates and manages trekking routes, onboard staff members, assigns staff to treks, manages user access (blacklist/deactivate), views platform analytics, and executes automated Celery batch jobs.
2. **Trek Staff:** Logs into assigned portals to update slot counts, toggle trek statuses (`Open`, `Closed`, `Completed`), and manage registered trekkers.
3. **Trekkers (Users):** Self-registers, browses open treks with real-time Redis caching, filters by difficulty, duration, and price, books available slots with overbooking prevention, manages booking history, and exports personal trekking records via Celery async CSV generation.

---

### 3. FRAMEWORKS & TECHNOLOGIES USED

| Component | Technology / Framework | Purpose |
| :--- | :--- | :--- |
| **Backend API** | Python 3, Flask 3.0 | RESTful API service & HTTP routing |
| **Database** | SQLite + Flask-SQLAlchemy | Programmatic ORM model & DB creation |
| **Authentication** | Flask-JWT-Extended | Role-based token access control (JWT) |
| **Caching** | Redis + Flask-Caching | In-memory caching for public trek endpoints |
| **Batch & Async Jobs** | Celery + Redis Broker | Asynchronous CSV export, daily reminders & monthly HTML report generation |
| **Frontend UI** | Vue.js 3 (CDN), Bootstrap 5 | Reactive Single Page Application & responsive glassmorphism design |
| **Data Visualization**| Chart.js | Admin dashboard charts (Booking trends, difficulty breakdown) |

---

### 4. DATABASE ER DIAGRAM & MODEL SCHEMA

```mermaid
erDiagram
    USER ||--o{ BOOKING : "places"
    USER ||--o| STAFF_PROFILE : "has"
    USER ||--o{ TREK : "assigned_staff"
    TREK ||--o{ BOOKING : "contains"
    USER ||--o{ NOTIFICATION : "receives"

    USER {
        int id PK
        string email UK
        string password_hash
        string role "admin | staff | user"
        string name
        string contact
        string status "active | blacklisted | deactivated"
        datetime created_at
    }

    STAFF_PROFILE {
        int id PK
        int user_id FK
        string contact_details
        string expertise
        string status "Available | Assigned | On Leave"
    }

    TREK {
        int id PK
        string name
        string location
        string difficulty "Easy | Moderate | Hard"
        int duration
        int total_slots
        int available_slots
        float price
        int assigned_staff_id FK
        string status "Open | Closed | Completed | Pending"
        string start_date
        string end_date
        text description
    }

    BOOKING {
        int id PK
        int user_id FK
        int trek_id FK
        datetime booking_date
        string status "Booked | Cancelled | Completed"
        string payment_status "Paid | Pending"
        int slots_booked
        float total_price
    }

    NOTIFICATION {
        int id PK
        int user_id FK
        text message
        datetime created_at
        boolean is_read
    }
```

---

### 5. API RESOURCE ENDPOINTS

| HTTP Method | Endpoint Path | Role Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Trekker self-registration |
| `POST` | `/api/auth/login` | Public | Unified login returning JWT token & role |
| `GET` | `/api/auth/me` | Authenticated | Retrieve current user profile |
| `GET` | `/api/treks` | Public / User | Fetch open treks (Redis cached) |
| `POST` | `/api/treks/<id>/book` | Trekker User | Book trek slots with validation checks |
| `GET` | `/api/user/bookings` | Trekker User | Retrieve user booking history |
| `POST` | `/api/user/bookings/<id>/cancel` | Trekker User | Cancel booking and refund available slot |
| `POST` | `/api/user/export-history` | Trekker User | Trigger async Celery job for CSV export |
| `GET` | `/api/staff/treks` | Trek Staff / Admin | View treks assigned to logged-in staff |
| `GET` | `/api/staff/treks/<id>/participants` | Trek Staff / Admin | List registered trekkers for a trek |
| `PUT` | `/api/staff/treks/<id>/status` | Trek Staff / Admin | Update trek slots and status |
| `GET` | `/api/admin/stats` | Super Admin | Dashboard summary & analytics charts |
| `GET` | `/api/admin/users` | Super Admin | Search/filter all system users |
| `PUT` | `/api/admin/users/<id>/status` | Super Admin | Blacklist or deactivate user/staff |
| `POST` | `/api/admin/treks` | Super Admin | Create a new trekking route |
| `PUT/DELETE` | `/api/admin/treks/<id>` | Super Admin | Modify or delete a trekking route |
| `POST` | `/api/admin/trigger-monthly-report` | Super Admin | Trigger Celery monthly HTML report |
| `POST` | `/api/admin/trigger-daily-reminders` | Super Admin | Trigger Celery daily reminder job |

---

### 6. AI / LLM DECLARATION
- **AI Tool Used:** Antigravity AI Coding Assistant (Google DeepMind)
- **Extent of Usage:** Assisting in structural architecture design, Flask API route implementation, Vue 3 CDN component state management, Celery task definitions, and documentation synthesis.
- **Student Understanding:** The student maintains full understanding of all database models, Flask-JWT authentication flows, Redis caching invalidation, and Celery asynchronous task execution.

---

### 7. VERIFICATION & EXECUTION INSTRUCTIONS
1. Execute the single startup script:
   ```bash
   chmod +x run.sh
   ./run.sh
   ```
2. Open browser at `http://127.0.0.1:5000`.
3. Pre-configured Credentials:
   - **Admin:** `admin@trek.com` / `admin123`
   - **Staff:** `alex.staff@trek.com` / `staff123`
   - **Trekker:** `trekker@gmail.com` / `user123`
