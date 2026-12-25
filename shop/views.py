from django.shortcuts import render, get_object_or_404, redirect
from django.db.models import Q, Avg
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from shop.models import Product, ProductReview, WishlistItem
from orders.models import OrderItem, OrderNotification
from accounts.models import CustomerProfile


def home(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    selected_sort = request.GET.get("sort", "newest")
    in_stock_only = request.GET.get("in_stock") == "1"

    products = Product.objects.all().order_by("-created_at")

    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )

    if category:
        products = products.filter(category=category)

    if in_stock_only:
        products = products.filter(stock__gt=0)

    sort_options = {
        "newest": "-created_at",
        "price_low": "price",
        "price_high": "-price",
        "name": "name",
    }

    if selected_sort not in sort_options:
        selected_sort = "newest"

    products = products.order_by(sort_options[selected_sort])

    categories = Product.objects.order_by("category").values_list(
        "category", flat=True
    ).distinct()

    recently_viewed_ids = request.session.get("recently_viewed", [])
    recently_viewed_lookup = {
        item.pk: item
        for item in Product.objects.filter(pk__in=recently_viewed_ids)
    }
    recently_viewed_products = [
        recently_viewed_lookup[product_id]
        for product_id in recently_viewed_ids
        if product_id in recently_viewed_lookup
    ]

    user_profile = None
    unread_notifications = 0

    if request.user.is_authenticated:
        user_profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        unread_notifications = OrderNotification.objects.filter(
            user=request.user, is_read=False
        ).count()

    return render(request, "home.html", {
        "user_profile": user_profile,
        "unread_notifications": unread_notifications,
        "products": products,
        "categories": categories,
        "query": query,
        "selected_category": category,
        "selected_sort": selected_sort,
        "in_stock_only": in_stock_only,
        "recently_viewed_products": recently_viewed_products,
    })


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)

    recently_viewed_ids = request.session.get("recently_viewed", [])
    recently_viewed_ids = [
        item_id for item_id in recently_viewed_ids
        if item_id != product.pk
    ]
    recently_viewed_ids.insert(0, product.pk)
    request.session["recently_viewed"] = recently_viewed_ids[:6]

    reviews = product.reviews.select_related("user").all()

    can_review = False
    existing_review = None

    if request.user.is_authenticated:
        existing_review = ProductReview.objects.filter(
            product=product,
            user=request.user
        ).first()

        has_delivered_order = OrderItem.objects.filter(
            order__user=request.user,
            order__order_status="delivered",
            product=product
        ).exists()

        can_review = has_delivered_order and existing_review is None

    return render(request, "product_detail.html", {
        "product": product,
        "reviews": reviews,
        "average_rating": reviews.aggregate(average=Avg("rating"))["average"],
        "review_count": reviews.count(),
        "can_review": can_review,
        "existing_review": existing_review,
    })


@login_required(login_url="/accounts/login/")
def submit_review(request, pk):
    if request.method != "POST":
        return redirect("product_detail", pk=pk)

    product = get_object_or_404(Product, pk=pk)

    has_delivered_order = OrderItem.objects.filter(
        order__user=request.user,
        order__order_status="delivered",
        product=product
    ).exists()

    if not has_delivered_order:
        return redirect("product_detail", pk=pk)

    if ProductReview.objects.filter(
        product=product,
        user=request.user
    ).exists():
        return redirect("product_detail", pk=pk)

    rating = request.POST.get("rating", "")
    title = request.POST.get("title", "").strip()
    comment = request.POST.get("comment", "").strip()

    if (
        not rating.isdigit()
        or int(rating) not in range(1, 6)
        or not title
        or len(title) > 150
        or not comment
    ):
        return redirect("product_detail", pk=pk)

    ProductReview.objects.create(
        product=product,
        user=request.user,
        rating=int(rating),
        title=title,
        comment=comment,
    )

    return redirect("product_detail", pk=pk)




@login_required(login_url="/accounts/login/")
def wishlist_view(request):
    items = WishlistItem.objects.filter(user=request.user).select_related("product")
    return render(request, "wishlist.html", {"wishlist_items": items})


@login_required(login_url="/accounts/login/")
@require_POST
def add_to_wishlist(request, pk):
    product = get_object_or_404(Product, pk=pk)
    WishlistItem.objects.get_or_create(user=request.user, product=product)
    return redirect("wishlist")


@login_required(login_url="/accounts/login/")
@require_POST
def remove_from_wishlist(request, pk):
    WishlistItem.objects.filter(user=request.user, product_id=pk).delete()
    return redirect("wishlist")
