# Smart Xerox Center – Online Printing & Xerox Shop Management System

A complete, professional, production-ready **Smart Xerox Center – Online Printing & Xerox Shop Management System** built using **Python Django**, **PyMuPDF**, **ReportLab**, **Razorpay**, and a dedicated **Local Windows Print Agent**.

---

## 🌟 Key Features

### 1. Customer QR Code & Self-Service Portal
- Scan the shop counter QR code on any mobile browser.
- Drag-and-drop or tap to upload **PDF, JPG, JPEG, and PNG** files.
- **Automated PDF Page Count Detection** via PyMuPDF.
- Instant visual preview of document page 1.
- Select printing preferences:
  - Paper Size: **A4, A3, Legal**
  - Color Mode: **Black & White (₹2.00/page) vs Colour (₹10.00/page)**
  - Sides: **Single-Sided vs Double-Sided (₹1.50/side duplex rate)**
  - Number of Copies & Orientation (Portrait / Landscape)
  - Page Range: **All Pages vs Custom Selection** (e.g., `1-5, 8, 11-14`)
  - Paper Quality: **75 GSM Standard vs 100 GSM Bond**
  - Finishing Services: **Spiral Binding (₹40), Stapling (₹5), Lamination (₹20), Urgent Priority Rush (+₹20)**
- **Real-Time Dynamic Price Calculator**: Live breakdown with subtotal, applicable taxes, and total before order placement.

### 2. Multi-Channel Payment System
- **Razorpay Test Mode**: Integrated online checkout with HMAC-SHA256 signature verification.
- **Shop UPI QR Transfer**: Dynamic UPI intent QR display (`rahulpatel@okaxis`), customer submits 12-digit UTR for counter verification.
- **Cash at Shop Counter**: Pay upon physical collection.
- **Test Mode Simulator**: Instant one-click mock payment simulation for development and QA.

### 3. Live Order Tracking & Invoicing
- Public live tracking page accessible via secure unguessable UUID order token (`/track/<order_token>/`).
- Stepper Progress Timeline:
  `Pending Payment → Paid → In Print Queue → Printing → Ready for Collection → Delivered`
- Automatic status polling without full page reload.
- **Professional PDF Invoice Generation** using ReportLab featuring shop logo, GSTIN, itemized rates, customer details, and embedded tracking QR.

### 4. Automated Print Queue & Local Print Agent
- Integrated print queue manager in admin console.
- **Local Print Agent (`printing/print_agent.py`)**: Standalone Python daemon that runs on the shop counter PC, securely polls for approved jobs over tokenized REST API, and dispatches them directly to the **Windows Print Spooler** (`win32print`).
- Fallback manual printing and virtual simulation for cross-platform deployments.

### 5. Admin & Staff SaaS Dashboard
- **10 KPI Statistic Cards**: Total Orders, Today's Orders, Pending Queue, Printing Jobs, Completed Orders, Total Revenue, Today's Revenue, Pending Payments, Total Customers, Active Printers.
- **Interactive Chart.js Visualizations**: Daily Sales & Volume, B&W vs Colour ratio, Payment Method Distribution, Popular Finishing Services.
- **Comprehensive Order Management**: Search by ID/Customer/Phone, status filters, printer assignment, and activity audit logs.
- **Printer Management**: Register printers, configure spooler names, run test prints.
- **Editable Pricing Matrix**: Adjust rates per page and finishing fees in real time without code modifications.
- **Printable Shop QR Standee**: Formatted A4 standee for counter display.
- **Reports & Analytics**: Filterable sales reports with **Excel (.xlsx)** and **CSV** export.

---

## 🛠️ Tech Stack

- **Backend**: Python 3.12+, Django 5.1
- **Database**: SQLite (PostgreSQL-ready)
- **PDF & Document Engine**: PyMuPDF (`pymupdf`), Pillow
- **PDF Invoicing**: ReportLab
- **QR Generation**: Python `qrcode`
- **Excel Export**: `openpyxl`
- **Frontend**: HTML5, CSS3, Bootstrap 5.3, Bootstrap Icons, JavaScript
- **Charts**: Chart.js 4.4
- **Payments**: Razorpay SDK & UPI

---

## 🚀 Quick Start Guide

### 1. Install Dependencies
```powershell
python -m pip install -r requirements.txt
```

### 2. Apply Database Migrations & Seed Demo Data
```powershell
python manage.py migrate
python manage.py seed_demo_data
```

### 3. Run Development Web Server
```powershell
python manage.py runserver
```
Visit the application in your browser:
- **Customer Print Portal**: [http://127.0.0.1:8000/portal/](http://127.0.0.1:8000/portal/)
- **Admin Dashboard**: [http://127.0.0.1:8000/dashboard/](http://127.0.0.1:8000/dashboard/)
- **Staff / Admin Login**: [http://127.0.0.1:8000/accounts/login/](http://127.0.0.1:8000/accounts/login/)

---

## 🔑 Default Demo Accounts

| Role | Username | Password | Access Level |
|---|---|---|---|
| **Super Admin / Shop Owner** | `admin` | `admin123` | Full system access, pricing, settings, reports |
| **Staff Member** | `staff` | `staff123` | Print queue, order dispatch, status updates |
| **Registered Customer** | `customer` | `customer123` | Document upload, order history, invoice download |

*(Preset fill buttons are available directly on the login page for instant one-click testing.)*

---

## 🖨️ Running the Local Print Agent

On the shop counter PC connected to the USB printer:
```powershell
python printing/print_agent.py --server http://127.0.0.1:8000 --token sxc_agent_secret_token_rahul_patel_2026
```
The agent will sync heartbeats with the Django server, poll for approved paid jobs, download the secure document, and dispatch it to the Windows Print Spooler.

---

## 🧪 Running Automated Tests

Run the complete test suite:
```powershell
python manage.py test tests
```
Tests cover pricing formulas (duplex, copies, extras), PyMuPDF page counting, order creation, Razorpay HMAC signature verification, ReportLab PDF generation, agent token security, and role-based permissions.
