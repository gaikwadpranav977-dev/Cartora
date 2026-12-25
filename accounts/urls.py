from django.urls import path
from . import views

urlpatterns = [
    path("my-account/", views.customer_dashboard, name="customer_dashboard"),
    path("addresses/", views.address_book, name="address_book"),
    path("notifications/", views.customer_notifications, name="customer_notifications"),
    path("profile/photo/", views.update_profile_photo, name="update_profile_photo"),
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/orders/", views.admin_orders, name="admin_orders"),
    path("dashboard/orders/<int:pk>/", views.admin_order_detail, name="admin_order_detail"),
    path("dashboard/orders/<int:pk>/update/", views.update_admin_order, name="update_admin_order"),
    path("profile/", views.profile, name="profile"),
    path("privacy-policy/", views.privacy_policy, name="privacy_policy"),
    path("terms/", views.terms_conditions, name="terms_conditions"),
    path("orders/", views.order_history, name="order_history"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/invoice/", views.download_invoice, name="download_invoice"),
]
