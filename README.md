# ENLOG E-commerce Backend

This is a Django-based eCommerce backend system with advanced features including:

- Product management with stock handling, soft/hard deletes  
- Order management with automatic stock updates  
- Product reviews nested under products  
- Caching for faster queries  
- Pagination and filtering  
- JWT authentication  
- Redis monitoring  
- User authentication, password reset, and profile updates  

---

## 🚀 Features

### 🛍️ Products

- CRUD operations with stock validation  
- Soft delete, hard delete, and recovery  
- Filtering, search, and pagination  
- Integration with Orders for automatic stock management  
- Caching for faster product queries  

### 📦 Orders

- CRUD operations with secure JWT authentication  
- Stock decrement on order creation  
- Stock restoration on order cancellation  
- Status updates, soft delete, hard delete, and recovery  
- Search and pagination  

### ⭐ Reviews

- Nested under products  
- Create, list, update, delete  
- One review per user per product  
- Pagination  

### 👤 Users

- Email-based authentication  
- Profile update  
- Change password  
- Forgot/reset password  

### ⚙️ Miscellaneous

- Redis monitoring endpoint  
- Static & media handling for development  
- Advanced logging and error handling  

---

## ⚙️ Installation

### 1. Clone the repository

```bash
git clone https://github.com/Ankit-7777/e-commerce-.git
cd e-commerce-
````

### 2. Create a virtual environment

```bash
python -m venv .env
source .env/bin/activate  # Linux/Mac
.env\Scripts\activate     # Windows
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Apply migrations

```bash
python manage.py migrate
```

### 5. Create a superuser (optional)

```bash
python manage.py createsuperuser
```

### 6. Run the development server

```bash
python manage.py runserver
```

### 7. Start Redis and Daphne for WebSockets

```bash
redis-server
daphne Ecommerce.asgi:application --port 8000
```

---

## 🔐 Environment Variables

Create a `.env` file at the root with:

```bash
DEBUG=True
SECRET_KEY=your-secret-key
DATABASE_URL=postgres://user:password@localhost:5432/dbname
REDIS_URL=redis://localhost:6379/0
```

---

## ⚡ Caching

* Product and category listings are cached using Redis.
* Cache is automatically invalidated on create/update/delete operations.

---

## 📄 Pagination

* All listing endpoints use custom pagination: `MyPageNumberPagination`.
* Supports `page` and `per_page` query params.

---

## 🧪 Quick Commands Summary

```bash
git clone <repo-url>
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
daphne Ecommerce.asgi:application --port 8000
redis-server
```

---

## 🧾 License

This project is licensed under the **MIT License**.
