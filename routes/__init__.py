from routes.admin import admin_bp
from routes.auth import auth_bp
from routes.inventory import inventory_bp
from routes.medicine import medicine_bp
from routes.pharmacy import pharmacy_bp
from routes.user import user_bp

__all__ = [
    "auth_bp",
    "user_bp",
    "medicine_bp",
    "pharmacy_bp",
    "inventory_bp",
    "admin_bp",
]
