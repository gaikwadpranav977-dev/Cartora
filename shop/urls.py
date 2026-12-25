from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("wishlist/", views.wishlist_view, name="wishlist"),
    path("wishlist/add/<int:pk>/", views.add_to_wishlist, name="add_to_wishlist"),
    path("wishlist/remove/<int:pk>/", views.remove_from_wishlist, name="remove_from_wishlist"),
    path("product/<int:pk>/", views.product_detail, name="product_detail"),
    path("product/<int:pk>/review/", views.submit_review, name="submit_review"),
]
