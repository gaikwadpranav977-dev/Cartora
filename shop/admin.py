from django.contrib import admin
from .models import Product, ProductReview, WishlistItem


admin.site.register(Product)
admin.site.register(WishlistItem)


@admin.register(ProductReview)
class ProductReviewAdmin(admin.ModelAdmin):
    list_display = ("product", "user", "rating", "title", "created_at")
    list_filter = ("rating", "created_at")
    search_fields = ("product__name", "user__username", "title", "comment")
    readonly_fields = ("created_at",)
