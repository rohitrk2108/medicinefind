# MedFind — Medicine Availability and Nearby Pharmacy Finder

**Tagline:** *Find Medicines. Find Pharmacies. Save Time.*

---

## 1. Project Overview

**MedFind** is a full-stack healthcare web platform built with Python (Flask), SQLAlchemy, MySQL, HTML5, CSS3, and modular JavaScript. It solves the everyday problem where patients and caregivers waste hours visiting multiple medical stores looking for required medicines without knowing which pharmacy has them in stock.

Through a centralized portal with role-based access control:
- **Customers** can search medicines by name, brand, generic compound, or category, inspect pharmacy-reported availability, compare prices, check distances using Browser Geolocation or manual City/PIN fallback, view pharmacies on an interactive map, get directions, and call stores before visiting.
- **Pharmacies** can register their medical store with drug license details, await administrator approval, and manage their medicine inventory (add, update quantity/price, mark stock confirmed/unconfirmed, or delete items).
- **Administrators** can review and approve/reject pending pharmacy registrations, verify pharmacy profiles, activate/deactivate user accounts, manage the master medicine catalog, and inspect analytics charts and audit logs.

> **Important Medical Disclaimer:** MedFind displays pharmacy-reported stock availability and neutral catalog descriptions for informational convenience only. It does **not** provide diagnosis, prescriptions, or treatment recommendations. Always contact the pharmacy to confirm availability before visiting.

---

## 2. Technology Requirements

- **Operating System:** Windows 11 (compatible with macOS/Linux)
- **IDE / Editor:** Visual Studio Code
- **Backend:** Python 3.10+ (tested on Python 3.14.7), Flask 3.x, Werkzeug (PBKDF2-SHA256 hashing), SQLAlchemy 2.x
- **Database:** MySQL Server 8.0+ (`mysql-connector-python` / `PyMySQL`) with an optional SQLite local development fallback (`ALLOW_SQLITE_DEV_FALLBACK=true`)
- **Frontend:** HTML5, responsive CSS3, Vanilla JavaScript (Fetch API, HTML5 Canvas fallback map), Chart.js (analytics charts with Canvas fallback)
- **Maps & Location:** Google Maps JavaScript API, Google Places API, Google Directions API, Browser Geolocation API (with built-in interactive Development Map Fallback when `GOOGLE_MAPS_API_KEY` is blank)
- **Browser:** Google Chrome (or any modern browser)

---

## 3. Installation Steps

1. Open the project folder in **Visual Studio Code**:
   ```powershell
   cd "medicine-finder"
   ```
2. Ensure Python 3.10+ and MySQL Server 8.0+ are installed on your Windows 11 system.

---

## 4. Python Environment Setup

Create and activate a Python virtual environment, then install dependencies:

```powershell
# Create virtual environment
python -m venv .venv

# Activate virtual environment (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Install required Python packages
pip install -r requirements.txt
```

---

## 5. MySQL Database Configuration

1. Start **MySQL Server** on Windows 11 (e.g., via MySQL Workbench, Services `MySQL80`, or XAMPP).
2. Open MySQL CLI or MySQL Workbench and execute the schema and demonstration seed scripts in order:
   ```sql
   SOURCE database/schema.sql;
   SOURCE database/seed.sql;
   ```
   Or from PowerShell:
   ```powershell
   mysql -u root -p < database/schema.sql
   mysql -u root -p < database/seed.sql
   ```
3. This creates the normalized **`medicine_finder_db`** database with 6 tables:
   - `users` (customers, pharmacy owners, admins, `is_active` flag)
   - `pharmacies` (store details, license `registration_number`, `approval_status`, `is_verified`, lat/lng)
   - `medicines` (medicine name, brand, generic name, category, neutral description)
   - `pharmacy_inventory` (unique `(pharmacy_id, medicine_id)`, `quantity`, `price`, `last_updated`, `availability_status`)
   - `search_history` (logged-in user recent searches)
   - `pharmacy_approval_logs` (audit trail of admin approvals/rejections/verifications)

### Stock Availability Rules
- **In Stock:** `quantity > 10` (and recently updated/confirmed)
- **Low Stock:** `1 <= quantity <= 10`
- **Out of Stock:** `quantity == 0`
- **Availability Not Confirmed:** explicitly unconfirmed OR `last_updated` older than `STOCK_STALE_DAYS` (default: 7 days)

> **Local Development Fallback Note:** If MySQL Server is not yet running and `ALLOW_SQLITE_DEV_FALLBACK=true` is set in `.env`, the application logs a warning and falls back to `instance/medfind_dev.db` (SQLite) while displaying a clear Development Mode notice banner. Set `ALLOW_SQLITE_DEV_FALLBACK=false` in production to enforce MySQL-only startup.

---

## 6. Google Maps API Setup

1. Go to the [Google Cloud Console](https://console.cloud.google.com/).
2. Create or select a project and enable:
   - **Maps JavaScript API**
   - **Places API**
   - **Directions API**
3. Create an API key under **Credentials** and restrict it by HTTP referrer (`http://127.0.0.1:5000/*` and `http://localhost:5000/*` for local development).
4. Paste the key into `.env`:
   ```env
   GOOGLE_MAPS_API_KEY=your_actual_google_maps_api_key
   ```

> **Development Map Fallback:** If `GOOGLE_MAPS_API_KEY` is left blank, MedFind automatically activates a clearly labelled **Development Map Fallback** powered by an interactive HTML5 Canvas coordinate map (supporting zoom, pan, clickable pharmacy markers, Haversine distance calculations, route lines, and external `"Open in Google Maps"` links).

---

## 7. Environment Variable Configuration

Copy `.env.example` to `.env` (a working `.env` is already included for local development) and update your values:

```env
FLASK_APP=app.py
FLASK_ENV=development
FLASK_DEBUG=false
SECRET_KEY=replace-with-a-long-random-secret-key
SESSION_COOKIE_SECURE=false

DB_BACKEND=mysql
DB_HOST=127.0.0.1
DB_PORT=3306
DB_NAME=medicine_finder_db
DB_USER=root
DB_PASSWORD=your_mysql_password
MYSQL_DRIVER=mysql+mysqlconnector

ALLOW_SQLITE_DEV_FALLBACK=true
SQLITE_DB_PATH=instance/medfind_dev.db
STOCK_STALE_DAYS=7
GOOGLE_MAPS_API_KEY=
```

Never commit `.env` with real production passwords or keys to version control.

---

## 8. How to Run the Flask Application

With your virtual environment activated inside `medicine-finder/`:

```powershell
python app.py
```

Open Google Chrome and visit:
- Home Page: `http://127.0.0.1:5000/`
- Find Medicines: `http://127.0.0.1:5000/medicines`
- Nearby Pharmacies: `http://127.0.0.1:5000/pharmacies`
- Login: `http://127.0.0.1:5000/login`
- Register: `http://127.0.0.1:5000/register`

### Running Automated Tests
Run the integration test suite covering all 15 required scenarios:
```powershell
python tests/test_app.py
```

---

## 9. Demo Login Instructions

All sample accounts and records are clearly labelled as **demonstration data** in the database and UI. You can also click the 1-click autofill buttons on `/login`:

| Role | Email | Password | Notes |
|---|---|---|---|
| **Customer** | `aarav.sharma@medfind.demo` | `Customer@123` | View dashboard, search history, nearby pharmacies |
| **Pharmacy (Approved)** | `apollo.indiranagar@medfind.demo` | `Pharmacy@123` | Manage stock for MedPlus Care Pharmacy (Demo) |
| **Pharmacy (Pending)** | `careplus.hsr@medfind.demo` | `Pharmacy@123` | Pending approval demo (approve via Admin portal) |
| **Administrator** | `admin@medfind.demo` | `Admin@123` | Approve pharmacies, manage users & medicines, view charts |

---

## 10. Troubleshooting

- **Issue: `python` opens Microsoft Store or fails with "file cannot be accessed by the system" on Windows 11.**  
  Disable the Windows App Execution Alias for `python.exe` in **Settings -> Apps -> Advanced app settings -> App execution aliases**, or invoke Python directly using the path where Python 3 is installed (e.g., `C:\Users\<User>\AppData\Local\Python\bin\python.exe`).
- **Issue: MySQL connection error (`Access denied` or `Can't connect to MySQL server`).**  
  Verify MySQL Service is running (`services.msc` -> `MySQL80`), verify port `3306`, ensure `medicine_finder_db` exists (`SOURCE database/schema.sql`), and check `DB_USER` / `DB_PASSWORD` in `.env`.
- **Issue: `No module named 'mysql'`.**  
  Run `pip install -r requirements.txt` inside the activated `.venv` so `mysql-connector-python` and `PyMySQL` are installed.
- **Issue: `403 Invalid or missing CSRF token` on POST/PUT/DELETE requests.**  
  Ensure cookies are enabled in your browser and refresh the page before submitting forms. Direct API tests should fetch `/api/csrf-token` first and pass the token in the `X-CSRF-Token` header.
- **Issue: Geolocation prompt denied in Chrome.**  
  Use the **Enter City, Locality, or PIN Code** option (e.g., `Indiranagar`, `Koramangala`, `560038`) in the Location Modal or search bar.

---

## Project Folder Structure

```text
medicine-finder/
    app.py
    config.py
    requirements.txt
    .env
    .env.example
    README.md
    database/
        schema.sql
        seed.sql
        db.py
    models/
        __init__.py
        user.py
        pharmacy.py
        medicine.py
        inventory.py
    routes/
        __init__.py
        security.py
        auth.py
        user.py
        medicine.py
        pharmacy.py
        inventory.py
        admin.py
    templates/
        base.html
        index.html
        login.html
        register.html
        user_dashboard.html
        pharmacy_dashboard.html
        admin_dashboard.html
        medicine_search.html
        pharmacy_details.html
        info_page.html
    static/
        css/
            style.css
            dashboard.css
        js/
            main.js
            medicine_search.js
            maps.js
            dashboard.js
        images/
            logo.svg
            hero-illustration.svg
    tests/
        test_app.py
```
