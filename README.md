# MIZAN — Online Shopping Web Application (Django)

A clean, responsive full-stack e-commerce web application built with **Python 3.13**, **Django 5.2 LTS**, **HTML5**, **CSS3**, and **JavaScript**. Designed with a realistic **white and dark maroon** shopping theme (`#541C2B`, `#762B3C`, `#FFFFFF`, `#F7F5F4`, `#252525`, `#E5E5E5`).

---

## Features Implemented

### Storefront & Catalog
- **Homepage** inspired by familiar Indian e-commerce stores: top announcement bar, clean text-based `MIZAN` logo, persistent search bar, Login/Account, Wishlist (live count), Cart (live count), horizontal category navigation strip, promotional banner, Shop by Category grid, Featured Products, Best Sellers, New Arrivals, category-wise product sections, newsletter subscription, and footer.
- **12 Categories & 48 Sample Products** seeded idempotently via `python manage.py seed_mizan`:
  Men's Clothing, Women's Clothing, Shoes, Bags, Watches, Mobile Phones, Laptops, Headphones, Accessories, Kids, Home Appliances, and Electronics.
- **Real Local Product Photography**: 139 genuine studio product photographs stored locally under `static/images/products/` (each of the 48 products has its own unique primary photo plus multi-angle gallery images) and 3 real banner photographs under `static/images/banners/`.
- **Product Cards**: Product image, category, name, star rating pill & count, selling price, original MRP, discount percentage, Add to Cart button, and working Wishlist heart toggle.
- **Product Detail Page**: Multi-photo thumbnail gallery, pricing & discount breakdown, stock indicator, interactive Size/Variant & Colour selectors, quantity stepper, Add to Cart, Buy Now, Wishlist button, product specifications, and related products.
- **Search, Filtering & Sorting**: Search by name/category/SKU, filter by category, price range, and in-stock availability, sort by featured/newest/top-rated/price/name, and pagination.
- **Wishlist**: Works for both guests (session-backed) and authenticated users (database-backed `WishlistItem`), merging automatically upon login.

### Accounts, Cart, Checkout & Admin
- Secure Django authentication (registration, login, POST-only logout, PBKDF2 hashing), profile editing, and saved address CRUD with per-user isolation.
- Unified cart (guest session + persistent DB `Cart`/`CartItem`) supporting add, remove, increment/decrement, stock validation, and selected size/colour persistence.
- Atomic **Cash on Delivery (COD)** checkout (`transaction.atomic()` + `select_for_update()`), unique order numbers (`MZN-YYYYMMDD-XXXXXX`), order confirmation, order history, and order details.
- Configured Django Admin for Categories, Products, Product Images (inline), Wishlist Items, Newsletter Subscribers, Contact Messages, Users/Profiles/Addresses, Carts, and Orders (with inline items and bulk status actions).

---

## Running Locally (PowerShell)

```powershell
cd "c:\Users\DELL\Desktop\mizan 1"
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_mizan
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py runserver
```

Open:
- Storefront: `http://127.0.0.1:8000/`
- Django Admin: `http://127.0.0.1:8000/admin/`

---

## Deployment (GitHub + Render)

- **Build Command**: `bash build.sh`
- **Start Command**: `gunicorn config.wsgi:application`
- **Database**: SQLite locally; PostgreSQL when `DATABASE_URL` is configured (`dj-database-url` + `psycopg[binary]`).
- **Static Files**: WhiteNoise (`CompressedManifestStaticFilesStorage`).
- **Required Env Vars**: `SECRET_KEY`, `DEBUG=False`, `DATABASE_URL` (on Render), `PYTHON_VERSION=3.13.1`.
