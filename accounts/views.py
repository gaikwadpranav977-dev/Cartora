from django.contrib.auth import login, logout
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from shop.models import Product
from orders.models import Order
from django.contrib.auth.decorators import login_required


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
    return render(request, "accounts/dashboard.html", {
        "products": products,
    })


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
    return render(request, "accounts/profile.html", {
        "profile_user": request.user,
    })

def privacy_policy(request):
    return render(request, "legal/privacy_policy.html")


def terms_conditions(request):
    return render(request, "legal/terms_conditions.html")
