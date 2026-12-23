from django.shortcuts import render, get_object_or_404
from django.db.models import Q
from .models import Product


def home(request):
    query = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()

    products = Product.objects.all().order_by("-created_at")

    if query:
        products = products.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )

    if category:
        products = products.filter(category=category)

    categories = Product.objects.order_by("category").values_list(
        "category", flat=True
    ).distinct()

    return render(request, "home.html", {
        "products": products,
        "categories": categories,
        "query": query,
        "selected_category": category,
    })


def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    return render(request, "product_detail.html", {"product": product})
