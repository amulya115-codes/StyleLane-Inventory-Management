# StyleLane – Fashion Inventory Management System

**StyleLane – Where Fashion Meets Innovation** is a cloud-native luxury fashion retail storefront and multi-role inventory management platform built with **Python Flask**, **HTML5/CSS3/JavaScript**, **Three.js**, **Chart.js**, and an **AWS Cloud Architecture** (EC2, RDS MySQL, ElastiCache Redis, SNS, API Gateway, and Cognito) with seamless zero-config local fallbacks.

> **Sample Data Attribution:** Product catalog patterns and historical monthly sales figures are inspired by sample Zara US dataset fashion inventory structures for educational demonstration only—this is **not** official live Zara inventory.

---

## Key Features

- **Luxury 3D Fashion Storefront**: Warm cream, beige, pure white, obsidian black, and soft blush pink theme with an interactive **Three.js** 3D couture backdrop and bespoke 3D editorial showcase.
- **15 Unique Fashion Products**: Every item has a distinct, accurate photograph matching its name (`Floral Summer Dress`, `Elegant Party Gown`, `Casual Denim Jacket`, `Traditional Anarkali Dress`, `Women's Formal Blazer`, `Silk Saree`, `Maxi Evening Dress`, `Crop Top`, `Palazzo Set`, `Men's Casual Shirt`, `Designer Kurti`, `Wedding Lehenga`, `Winter Woolen Coat`, `Women's Jeans`, `Floral Midi Dress`).
- **Four Role-Based Dashboards (RBAC)**:
  - **Customer (`/customer`)**: Browse & filter collection, shopping bag checkout, order history, and real-time shipment tracking.
  - **Administrator (`/admin`)**: Full product CRUD, user & role management, 4 Chart.js analytics charts, low-stock SNS alerts, AWS telemetry, and CSV export.
  - **Store Manager (`/manager`)**: Inline stock quantity updates, automatic stock status transitions, low-stock notifications, restock requests, and incoming/outgoing shipment tracking.
  - **Vendor (`/vendor`)**: View assigned products, manage supplied quantities, update purchase orders & delivery progress (auto-restocking store inventory on `Delivered`).
- **AWS Cloud Services + Local Development Fallbacks**:
  - **Database**: AWS RDS MySQL (`PyMySQL`) with automatic **SQLite** local fallback.
  - **Caching**: Amazon ElastiCache Redis (`redis`) with automatic **in-memory TTL cache** fallback.
  - **Notifications**: Amazon SNS (`boto3`) with local `stock_alerts` database simulator fallback.
  - **Authentication**: Amazon Cognito (`boto3`) with local Werkzeug password hashing & protected Flask sessions.

---

## Project Structure

```
StyleLane/
├── app.py                  # Flask application factory & entry point
├── config.py               # Environment-driven config (AWS + local fallbacks)
├── requirements.txt        # Python dependencies
├── README.md
├── .env.example            # Environment variable template
├── .gitignore
├── frontend/               # HTML pages rendered by Flask
│   ├── index.html          # Storefront + 3D Hero + 15 Products + Quotes
│   ├── login.html          # Role-based sign in + demo account buttons
│   ├── register.html       # Customer / Vendor registration
│   ├── customer.html       # Customer dashboard
│   ├── admin.html          # Administrator dashboard
│   ├── manager.html        # Store Manager dashboard
│   ├── vendor.html         # Vendor dashboard
│   └── unauthorized.html   # 403/404 access guard page
├── templates/
│   └── base.html           # Shared luxury layout, navbar, bag drawer, footer
├── static/
│   ├── css/style.css       # Responsive luxury design system
│   ├── js/app.js           # Storefront bag, checkout & utilities
│   ├── js/hero3d.js        # Three.js interactive 3D couture backdrop
│   └── images/
│       ├── hero-3d-fashion.jpg
│       └── products/       # 15 unique product photographs
├── database/
│   ├── schema.sql          # Relational schema (MySQL / SQLite)
│   └── sample_data.sql     # 15 products + historical sales demo data
├── models/
│   ├── __init__.py
│   └── db.py               # Unified RDS MySQL / SQLite layer & seeder
├── services/
│   ├── __init__.py
│   ├── cache_service.py    # ElastiCache Redis + local TTL fallback
│   ├── sns_service.py      # Amazon SNS + local alert simulator
│   ├── cognito_service.py  # Amazon Cognito + local secure auth fallback
│   └── analytics_service.py# KPI & Chart.js aggregation engine
├── routes/
│   ├── __init__.py         # RBAC decorators
│   ├── page_routes.py      # HTML pages & /health endpoint
│   ├── auth_routes.py      # Login, register, logout APIs
│   ├── product_routes.py   # Product CRUD & stock adjustment APIs
│   ├── order_routes.py     # Orders, checkout & shipment tracking APIs
│   ├── restock_routes.py   # Restock requests & vendor fulfillment APIs
│   └── admin_routes.py     # Analytics, user roles, alerts & CSV export
├── aws/
│   └── deployment-guide.md # Complete AWS EC2/RDS/ElastiCache/SNS/Cognito guide
└── tests/
    └── test_stylelane.py   # Automated pytest verification suite
```

---

## Step-by-Step Instructions to Run in Visual Studio Code

1. **Extract the ZIP** into a folder (e.g., `StyleLane/`) and open that folder in **Visual Studio Code** (`File → Open Folder...`).
2. Open the VS Code integrated terminal (`Ctrl + ~`).
3. Create and activate a Python virtual environment:
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Create your local `.env` file (optional—defaults already work out-of-the-box with SQLite):
   ```bash
   cp .env.example .env
   ```
6. Start the Flask server:
   ```bash
   python app.py
   ```
7. Open **http://127.0.0.1:5000** in your browser!

---

## Demo Accounts (Pre-Seeded on First Launch)

| Role | Email | Password | Dashboard URL |
| :--- | :--- | :--- | :--- |
| **Customer** | `customer@stylelane.com` | `Customer@123` | `/customer` |
| **Administrator** | `admin@stylelane.com` | `Admin@123` | `/admin` |
| **Store Manager** | `manager@stylelane.com` | `Manager@123` | `/manager` |
| **Vendor** | `vendor@stylelane.com` | `Vendor@123` | `/vendor` |

---

## Running Automated Tests

```bash
pytest -v
```

---

## AWS Cloud Deployment

See [aws/deployment-guide.md](aws/deployment-guide.md) for full instructions on deploying to **Amazon EC2**, **RDS MySQL**, **ElastiCache Redis**, **SNS**, **API Gateway**, and **Cognito**.
