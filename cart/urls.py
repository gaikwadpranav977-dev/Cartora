from django.urls import path
from . import views

urlpatterns = [
    path("", views.cart_detail, name="cart_detail"),
    path("add/<int:pk>/", views.add_to_cart, name="add_to_cart"),
    path("update/<int:pk>/", views.update_cart, name="update_cart"),
    path("remove/<int:pk>/", views.remove_from_cart, name="remove_from_cart"),
    path("apply-coupon/", views.apply_coupon, name="apply_coupon"),
    path("remove-coupon/", views.remove_coupon, name="remove_coupon"),
    path("checkout/", views.checkout, name="checkout"),
    path("demo-payment/<int:pk>/", views.demo_payment, name="demo_payment"),
]
