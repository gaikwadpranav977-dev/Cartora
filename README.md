# Cartora - E-Commerce Web Application

A Django-based e-commerce application developed as an internship project.

## Features

### Customer
- Registration, login and profile management
- Product catalogue and product details
- Search, filtering and sorting
- Shopping cart and wishlist
- Recently viewed products
- Coupons and discounts
- Checkout with demo payment flow
- Saved addresses
- Order history and tracking
- PDF invoices and notifications

### Administration
- Product and order management
- Sales and customer analytics
- Monthly sales overview
- Top products and low-stock monitoring

### Additional
- Privacy Policy and Terms and Conditions
- Responsive frontend

## Technology Stack
- Python 3.11
- Django 5.2
- SQLite
- HTML, CSS and JavaScript
- Git and GitHub

## Setup

1. Clone the repository:

   `git clone https://github.com/gaikwadpranav977-dev/Cartora.git`

2. Enter the project directory:

   `cd Cartora`

3. Create and activate a virtual environment:

   `python -m venv venv`

   `.\venv\Scripts\Activate.ps1`

4. Install dependencies:

   `pip install django pillow`

5. Configure the required environment variables locally.

6. Apply migrations:

   `python manage.py migrate`

7. Create an administrator:

   `python manage.py createsuperuser`

8. Start the server:

   `python manage.py runserver`

Open http://127.0.0.1:8000/ in your browser.

Admin panel: http://127.0.0.1:8000/admin/

## Demo Payment Notice

This is an educational internship project. Payment functionality is for demonstration and testing only.

## Developer

Developed as an internship project.
