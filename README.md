# Lifecare Hospital Management System (HMS)

[![Django Version](https://img.shields.io/badge/Django-6.1.3-092E20?style=for-the-badge&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Python Version](https://img.shields.io/badge/Python-3.13%20%7C%203.14-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![Database](https://img.shields.io/badge/PostgreSQL-16%2B-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=for-the-badge&logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![License](https://img.shields.io/badge/License-Proprietary-red?style=for-the-badge)](#license)

An enterprise-grade, multi-specialty **Hospital Management System** engineered with Python, Django, PostgreSQL, and Bootstrap 5. The platform unifies outpatient scheduling, electronic health records, clinical prescriptions, pharmacy inventory batch tracking, itemized medical billing, payment settlement, and executive intelligence dashboards into a secure, role-based medical portal.

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Project Objectives](#project-objectives)
- [Key Features](#key-features)
- [Role-Based Access Control](#role-based-access-control)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Project Directory Structure](#project-directory-structure)
- [Installation and Setup](#installation-and-setup)
- [PostgreSQL Configuration](#postgresql-configuration)
- [Running the Application](#running-the-application)
- [Automated Testing & Quality Assurance](#automated-testing--quality-assurance)
- [Security Architecture](#security-architecture)
- [License](#license)

---

## Overview

The **Lifecare Hospital Management System** is designed to streamline day-to-day healthcare workflows, eliminate paperwork overhead, and provide synchronized clinical and financial operations. It features a hospital-branded UI built on an enterprise Dark Navy (`#0a1f33`) and Teal (`#00a896`) design system, responsive data tables, dynamic Chart.js analytics, ReportLab-powered PDF prescription generation, and printable official financial receipts.

---

## Problem Statement

Traditional hospital environments frequently suffer from:
1. **Fragmented Workflows:** Disconnected patient reception, clinical documentation, dispensary inventory, and billing desks lead to delays and data duplication.
2. **Scheduling Conflicts:** Double-booked physicians, missed consultations, and lack of real-time slot conflict detection.
3. **Medication & Pharmacy Hazards:** Hand-written prescription errors, accidental dispensing of expired drug batches, and undetected stock depletion.
4. **Billing Inaccuracies:** Uncoordinated consultation fees, pharmacy charges, and diagnostic costs, making partial payment tracking and balance settlement error-prone.
5. **Lack of Executive Visibility:** Absence of unified reporting across patient volume, physician workload, dispensary safety thresholds, and daily hospital revenue.

---

## Project Objectives

- **Unified Digital Healthcare Ecosystem:** Integrate administrative, medical, inventory, and financial processes into a single web platform.
- **Strict Role-Based Authorization:** Securely segregate functionalities between Hospital Administrators, Attending Doctors, and Outpatient Patients.
- **Intelligent Consultation Scheduling:** Prevent slot collisions, doctor unavailability bookings, and past-date requests with validation.
- **Digital Electronic Prescriptions (Rx):** Enable physicians to prescribe pharmacy inventory medications with dosage and frequency instructions, including printable branded PDFs.
- **Closed-Loop Pharmacy Inventory Control:** Monitor batch numbers, stock minimum reorder thresholds, shelf-life expiration dates, and prevent prescribing depleted or expired medicines.
- **Itemized Billing & Multi-Channel Payments:** Generate bills linking appointments and pharmacy charges, support cash, cards, UPI, and net banking with balance recalculation.
- **Executive Intelligence & Analytics:** Real-time dashboards visualizing KPIs, 6-month historical trends, doctor workloads, and one-click CSV spreadsheet exports.

---

## Key Features

### 1. Patient Intake & Medical Dossiers
- Auto-generated unique Patient Identification Numbers (`PAT-XXXXXX`).
- Comprehensive electronic medical record tracking: blood group, date of birth, emergency contacts, clinical history, and billing records.
- Soft deactivation to protect medical and financial audit compliance.

### 2. Doctor Credentialing & Scheduling
- Staff profiling with department categorization, qualifications, years of experience, and consultation fees.
- Real-time on-duty / off-duty availability toggling.
- Patient assignment tracking and clinical workload distribution.

### 3. Consultation Booking & Workflow Engine
- Flexible outpatient appointment scheduling across 30-minute consultation windows (09:00 AM to 05:00 PM).
- Multi-tier validation: past-date blocking, same-day past-time checks, and physician/patient double-booking prevention.
- Explicit status transition pipeline: `PENDING` $\to$ `APPROVED` $\to$ `COMPLETED` / `REJECTED` / `CANCELLED`.
- Administrative appointment rescheduling with date/slot validation.

### 4. Electronic Prescriptions (Rx)
- Electronic prescription issuance tied to completed clinical appointments.
- Dynamic medication rows with dosage, administration frequency, duration, and dietary directions.
- Clinical safety guardrails: server-side rejection and UI lockout for expired batches or zero-stock dispensary items.
- ReportLab vector PDF prescription generation and print-optimized HTML templates.

### 5. Pharmacy Inventory & Batch Management
- Pharmaceutical batch tracking (`batch_number`, `manufacturer`, `unit_price`, `quantity`, `minimum_stock_level`, `expiry_date`).
- Multi-batch transparency: displays batch-level stock alongside aggregated total product stock across all active hospital batches.
- Visual alerts for `EXPIRED` batches, `OUT OF STOCK` products, and `LOW STOCK` reorder warnings.
- Safe deletion guards preventing permanent removal of medicines referenced in historical patient prescriptions.

### 6. Billing Operations & Multi-Channel Payments
- Itemized invoice creation breaking down consultation fees, pharmacy charges, and diagnostics.
- Settlement status tracking: `PENDING`, `PARTIAL`, and `PAID`.
- Multi-channel payment recording: Cash, Credit/Debit Cards, UPI / QR Code, and Net Banking.
- Accurate financial balance formulation:
  $$\text{Remaining Balance} = \text{Total Bill} - \sum \text{Successful Payments}$$
- Official printable payment receipts featuring cashier signatures, transaction references, cumulative paid sums, and outstanding balances.

### 7. Executive Intelligence & Reporting Center
- Interactive KPI cards for clinical appointments, admissions, revenue, and inventory health.
- Chart.js visual trendlines: 6-month rolling appointments volume, monthly settled revenue, payment channels, and department distributions.
- Instant CSV spreadsheet exports for appointments, patient demographics, physician workload, revenue receipts, and pharmacy inventory.

---

## Role-Based Access Control

The system implements strict role-based access control (RBAC) via custom decorators (`@admin_required`, `@doctor_required`, `@patient_required`) and object-level authorization checks:

| Feature / Module | Administrator | Attending Doctor | Registered Patient |
| :--- | :---: | :---: | :---: |
| **Executive Admin Dashboard** | Full Access | No Access (403) | No Access (403) |
| **Doctor Directory & Staff Management** | Full Access | View Only | View Specialists |
| **Patient Registration & Medical Records** | Full Access | Assigned Patients | Self Only |
| **Consultation Scheduling** | Manage & Reschedule | Approve / Reject / Complete | Book & Cancel Own |
| **Electronic Prescription Creation** | Audit Directory | Issue / Edit Own | View / Download Own |
| **Pharmacy Inventory & Pricing** | Full Access | View for Prescribing | No Access (403) |
| **Billing Ledger & Invoice Creation** | Full Access | View Associated | View / Pay Own |
| **Payment Recording** | Full Access | No Access (403) | View Receipts |
| **Analytics & CSV Data Exports** | Full Access | No Access (403) | No Access (403) |

---

## Technology Stack

- **Backend Framework:** [Django 6.1.3](https://www.djangoproject.com/) (Python 3.13 / 3.14)
- **Database Engine:** [PostgreSQL](https://www.postgresql.org/) (Production-ready relational database)
- **Database Driver:** `psycopg2-binary` 2.9.13
- **Frontend Framework:** [Bootstrap 5.3](https://getbootstrap.com/)
- **Iconography:** [Bootstrap Icons 1.11](https://icons.getbootstrap.com/)
- **Data Visualization:** [Chart.js](https://www.chartjs.org/)
- **PDF Document Engine:** [ReportLab 5.1](https://www.reportlab.com/)
- **Environment Management:** `python-dotenv` 1.2.4
- **Image Processing:** `Pillow` 13.0.0

---

## Project Directory Structure

```text
Hospital_Management_System/
├── accounts/                     # User authentication, CustomUser model, dashboards, RBAC
│   ├── backends.py               # Dual username/email authentication backend
│   ├── decorators.py             # Role-based access decorators (@admin_required, etc.)
│   ├── models.py                 # CustomUser with ADMIN, DOCTOR, PATIENT roles
│   ├── test_phase10_qa.py        # System-wide QA and integration test suite
│   ├── urls.py                   # Authentication and dashboard routing
│   └── views.py                  # Login, registration, dashboard dispatchers
├── appointments/                 # Outpatient booking engine and consultation workflow
│   ├── forms.py                  # Booking, rescheduling, and rejection forms
│   ├── models.py                 # Appointment, Prescription, PrescriptionItem models
│   ├── prescription_forms.py     # Dynamic medication row forms and validation
│   ├── prescription_pdf.py       # ReportLab PDF prescription generation
│   ├── prescription_views.py     # Role-segregated prescription views
│   └── views.py                  # Booking, approval, completion, and cancellation
├── billing/                      # Medical invoices, payments, and financial ledger
│   ├── forms.py                  # Bill creation and payment forms
│   ├── models.py                 # Bill and Payment models with balance properties
│   ├── urls.py                   # Billing endpoints
│   └── views.py                  # Invoice generation, payment recording, and receipts
├── doctors/                      # Medical staff profiles and department registries
│   ├── forms.py                  # Doctor profile creation and edit forms
│   ├── models.py                 # Doctor clinical credentials model
│   └── views.py                  # Staff directory, profile dossiers, availability toggle
├── hospital/                     # Django core project configuration
│   ├── asgi.py                   # ASGI entry point
│   ├── settings.py               # Main project settings (environment-driven)
│   ├── urls.py                   # Master URL dispatcher
│   └── wsgi.py                   # WSGI entry point
├── patients/                     # Electronic Medical Records (EMR) and patient profiles
│   ├── forms.py                  # Patient registration and demographic forms
│   ├── models.py                 # Patient model and unique ID generator
│   └── views.py                  # Patient directory, medical history, and status
├── pharmacy/                     # Dispensary inventory, batch control, and expiry audit
│   ├── forms.py                  # Medicine registration and batch update forms
│   ├── models.py                 # Medicine model with stock status and expiry properties
│   └── views.py                  # Inventory dashboard, multi-batch dossier, safe deletion
├── reports/                      # Executive intelligence, financial audit, and CSV exports
│   ├── urls.py                   # Analytics routing
│   ├── utils.py                  # Date range parsers and streaming CSV generator
│   └── views.py                  # Clinical, financial, workload, and pharmacy analytics
├── static/                       # Custom stylesheets and client-side JavaScript
│   ├── css/                      # dashboard.css, style.css (Navy & Teal hospital theme)
│   └── js/                       # dashboard.js (Sidebar toggling, Chart.js initializers)
├── templates/                    # Modular Django HTML5 templates
│   ├── accounts/                 # Dashboard views for Admin, Doctor, Patient
│   ├── appointments/             # Booking forms, consultation lists, prescriptions
│   ├── billing/                  # Invoices, payment ledgers, printable receipts
│   ├── doctors/                  # Doctor profiles and directory
│   ├── includes/                 # Reusable sidebar, navbar, footer, pagination
│   ├── patients/                 # Patient directory and dossiers
│   ├── pharmacy/                 # Inventory tables and batch dossiers
│   └── reports/                  # Executive dashboard and analytical ledgers
├── .env.example                  # Sanitized environment template (safe for Git)
├── .gitignore                    # Git exclusion rules (secrets, venv, media, cache)
├── manage.py                     # Django management script
└── requirements.txt              # Frozen Python dependencies
```

---

## Installation and Setup

### 1. Prerequisites
Ensure you have the following installed on your machine:
- **Python 3.13+** (or Python 3.12+)
- **PostgreSQL 15+** installed and running on `127.0.0.1:5432`
- **Git**

### 2. Clone the Repository
```bash
git clone https://github.com/your-username/hospital-management-system.git
cd hospital-management-system
```

### 3. Create and Activate a Virtual Environment

**On Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**On macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

---

## PostgreSQL Configuration

### 1. Create the Database
Open PostgreSQL terminal (`psql`) or pgAdmin and create the application database:
```sql
CREATE DATABASE hospital_db;
```

### 2. Configure Environment Variables
Copy the provided `.env.example` file to create a local `.env` file:

**On Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**On macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` and fill in your actual PostgreSQL credentials:
```env
# Django Core Settings
SECRET_KEY=your-custom-secret-key-replace-this
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost,testserver

# PostgreSQL Database Configuration
DB_NAME=hospital_db
DB_USER=postgres
DB_PASSWORD=your_actual_postgres_password
DB_HOST=127.0.0.1
DB_PORT=5432
```

> **Security Note:** The `.env` file is excluded from Git via `.gitignore`. Never commit or push sensitive database credentials or production secret keys to version control.

---

## Running the Application

### 1. Apply Database Migrations
Synchronize the PostgreSQL database schema:
```bash
python manage.py migrate
```

### 2. Create an Administrator Superuser
```bash
python manage.py createsuperuser
```
Follow the interactive prompts to specify an admin username, email, and password.

### 3. Start the Development Server
```bash
python manage.py runserver
```

Open your web browser and navigate to:
```text
http://127.0.0.1:8000/
```

### 4. Accessing Role Portals
- **Login Page:** `http://127.0.0.1:8000/accounts/login/`
- **Admin Dashboard:** `http://127.0.0.1:8000/accounts/dashboard/admin/`
- **Doctor Portal:** `http://127.0.0.1:8000/accounts/dashboard/doctor/`
- **Patient Portal:** `http://127.0.0.1:8000/accounts/dashboard/patient/`
- **Django Admin Console:** `http://127.0.0.1:8000/admin/`

---

## Automated Testing & Quality Assurance

The system includes unit and integration tests verifying cross-role authorization, appointment scheduling, electronic prescription authoring, pharmacy stock consistency, billing settlements, and reports:

### 1. Run Django System Check
```bash
python manage.py check
```

### 2. Verify Migration Consistency
```bash
python manage.py makemigrations --check --dry-run
python manage.py migrate --check
```

### 3. Execute the Full Test Suite
```bash
python manage.py test --noinput
```

### 4. Execute Module-Specific Test Suites
```bash
# Run Phase 10 End-to-End System QA Tests
python manage.py test accounts.test_phase10_qa --noinput

# Run Pharmacy & Reports Tests
python manage.py test pharmacy reports --noinput

# Run Appointment & Prescription Tests
python manage.py test appointments --noinput

# Run Billing Tests
python manage.py test billing --noinput
```

---

## Security Architecture

- **Credential Isolation:** Passwords hashed with Django's default PBKDF2 with SHA-256 algorithm.
- **Cross-Site Request Forgery (CSRF):** Enforced across all state-changing HTML form submissions.
- **Cross-Site Scripting (XSS) Prevention:** Contextual auto-escaping active across all template rendering contexts.
- **SQL Injection Prevention:** Strictly relies on Django ORM parameterized queries (`filter()`, `select_related()`, `aggregate()`); zero raw SQL concatenation.
- **Strict Role-Based Routing:** Unauthorized cross-role access is denied at the view level with HTTP 403 status pages.
- **Object-Level Security:** Invoices, prescriptions, and medical histories cannot be accessed by other patients.

---

## License

This project is licensed under private proprietary terms. All rights reserved.
Unauthorized copying, modification, distribution, or deployment without explicit authorization is strictly prohibited.
