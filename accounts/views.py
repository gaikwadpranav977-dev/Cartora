from django.contrib.auth import login, logout
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from shop.models import Product
from orders.models import Order
from django.contrib.auth.decorators import login_required
from django.db.models import Sum


def register_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("home")
    else:
        form = UserCreationForm()

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("home")

    if request.method == "POST":
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect("home")
    else:
        form = AuthenticationForm(request)

    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


@user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="/accounts/login/"
)
def dashboard(request):
    products = Product.objects.order_by("-created_at")
    orders = Order.objects.select_related("user").order_by("-created_at")

    context = {
        "products": products,
        "total_products": products.count(),
        "total_stock": sum(product.stock for product in products),
        "total_orders": orders.count(),
        "pending_orders": orders.filter(order_status="pending").count(),
        "processing_orders": orders.filter(
            order_status__in=["confirmed", "processing"]
        ).count(),
        "shipped_orders": orders.filter(order_status="shipped").count(),
        "delivered_orders": orders.filter(order_status="delivered").count(),
        "recent_orders": orders[:5],
        "total_sales": orders.filter(
            payment_status="paid"
        ).aggregate(total=Sum("total_amount"))["total"] or 0,
    }
    return render(request, "accounts/dashboard.html", context)


@login_required(login_url="/accounts/login/")
def order_history(request):
    orders = Order.objects.filter(user=request.user).order_by("-created_at")
    return render(request, "accounts/order_history.html", {
        "orders": orders,
    })

@login_required(login_url="/accounts/login/")
def order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        pk=pk,
        user=request.user
    )
    return render(request, "accounts/order_detail.html", {
        "order": order,
    })


@login_required(login_url="/accounts/login/")
def profile(request):
    if request.method == "POST":
        first_name = request.POST.get("first_name", "").strip()
        last_name = request.POST.get("last_name", "").strip()
        email = request.POST.get("email", "").strip()

        if len(first_name) > 150 or len(last_name) > 150:
            messages.error(request, "Names cannot exceed 150 characters.")
        elif len(email) > 254 or ("@" not in email and email):
            messages.error(request, "Please enter a valid email address.")
        else:
            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = email
            request.user.save(update_fields=["first_name", "last_name", "email"])
            messages.success(request, "Your profile has been updated successfully.")
            return redirect("profile")

    return render(request, "accounts/profile.html", {
        "profile_user": request.user,
    })

def privacy_policy(request):
    return render(request, "legal/privacy_policy.html")


def terms_conditions(request):
    return render(request, "legal/terms_conditions.html")



@user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="/accounts/login/"
)
def admin_orders(request):
    orders = Order.objects.select_related("user").order_by("-created_at")
    return render(request, "accounts/admin_orders.html", {
        "orders": orders,
        "status_choices": Order.STATUS_CHOICES,
        "payment_status_choices": Order.PAYMENT_STATUS_CHOICES,
    })


@user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="/accounts/login/"
)
@require_POST
def update_admin_order(request, pk):
    order = get_object_or_404(Order, pk=pk)

    order_status = request.POST.get("order_status", "")
    payment_status = request.POST.get("payment_status", "")

    valid_order_statuses = dict(Order.STATUS_CHOICES)
    valid_payment_statuses = dict(Order.PAYMENT_STATUS_CHOICES)

    if (
        order_status not in valid_order_statuses
        or payment_status not in valid_payment_statuses
    ):
        messages.error(request, "Please select valid order and payment statuses.")
        return redirect("admin_orders")

    order.order_status = order_status
    order.payment_status = payment_status
    order.save(update_fields=["order_status", "payment_status"])

    messages.success(request, f"Order #{order.id} updated successfully.")
    return redirect("admin_orders")


@user_passes_test(
    lambda user: user.is_active and user.is_superuser,
    login_url="/accounts/login/"
)
def admin_order_detail(request, pk):
    order = get_object_or_404(
        Order.objects.select_related("user").prefetch_related("items__product"),
        pk=pk
    )
    return render(request, "accounts/admin_order_detail.html", {
        "order": order,
    })
