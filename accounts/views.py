from django.contrib.auth import login, logout
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from shop.models import Product
from orders.models import Order, OrderNotification
from django.contrib.auth.decorators import login_required
from django.db.models import Sum, Count, F
from django.db.models.functions import TruncMonth
from django.contrib.auth import get_user_model
from datetime import timedelta
from django.utils import timezone
from orders.models import OrderItem
from django.http import HttpResponse
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle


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
    User = get_user_model()

    six_months_ago = timezone.now() - timedelta(days=180)

    monthly_sales = (
        orders.filter(
            payment_status="paid",
            created_at__gte=six_months_ago
        )
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(revenue=Sum("total_amount"), order_count=Count("id"))
        .order_by("month")
    )

    top_products = (
        OrderItem.objects.exclude(order__order_status="cancelled")
        .values("product__name")
        .annotate(
            units_sold=Sum("quantity"),
            revenue=Sum(F("price") * F("quantity"))
        )
        .order_by("-units_sold")[:5]
    )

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
        "total_customers": User.objects.filter(
            is_staff=False, is_superuser=False
        ).count(),
        "low_stock_products": products.filter(stock__lte=5).order_by("stock"),
        "low_stock_count": products.filter(stock__lte=5).count(),
        "top_products": top_products,
        "monthly_sales": monthly_sales,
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

@login_required(login_url="/accounts/login/")
def download_invoice(request, pk):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"),
        pk=pk,
        user=request.user
    )

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer, pagesize=A4,
        rightMargin=18 * mm, leftMargin=18 * mm,
        topMargin=18 * mm, bottomMargin=18 * mm
    )

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="CartoraTitle",
        parent=styles["Title"],
        textColor=colors.HexColor("#244C3A"),
        fontSize=25,
        spaceAfter=8
    ))

    elements = [
        Paragraph("CARTORA", styles["CartoraTitle"]),
        Paragraph("ORDER INVOICE", styles["Heading2"]),
        Paragraph(f"Invoice Number: CARTORA-{order.id:05d}", styles["Normal"]),
        Paragraph(f"Order Date: {order.created_at.strftime('%d %B %Y')}", styles["Normal"]),
        Spacer(1, 15),
        Paragraph("CUSTOMER DETAILS", styles["Heading2"]),
        Paragraph(f"Name: {order.customer_name or order.user.username}", styles["Normal"]),
        Paragraph(f"Email: {order.customer_email or order.user.email or 'Not provided'}", styles["Normal"]),
        Paragraph(f"Phone: {order.customer_phone or 'Not provided'}", styles["Normal"]),
        Spacer(1, 10),
        Paragraph("DELIVERY ADDRESS", styles["Heading2"]),
        Paragraph(
            "<br/>".join(filter(None, [
                order.address_line1, order.address_line2,
                order.city, order.state, order.pincode,
                order.shipping_address
            ])) or "Not provided",
            styles["Normal"]
        ),
        Spacer(1, 15),
        Paragraph("ORDERED PRODUCTS", styles["Heading2"])
    ]

    table_data = [["Product", "Quantity", "Unit Price", "Amount"]]
    subtotal = 0

    for item in order.items.all():
        line_total = item.price * item.quantity
        subtotal += line_total
        table_data.append([
            Paragraph(item.product.name, styles["Normal"]),
            str(item.quantity),
            f"Rs. {item.price:.2f}",
            f"Rs. {line_total:.2f}"
        ])

    product_table = Table(
        table_data,
        colWidths=[78 * mm, 22 * mm, 35 * mm, 35 * mm],
        repeatRows=1
    )
    product_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#244C3A")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D8DED8")),
        ("PADDING", (0, 0), (-1, -1), 8),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white, colors.HexColor("#F3F5F1")
        ])
    ]))

    elements.extend([product_table, Spacer(1, 18)])
    elements.extend([
        Paragraph(f"Subtotal: Rs. {subtotal:.2f}", styles["Normal"]),
        Paragraph(f"Coupon: {order.coupon_code or 'None'}", styles["Normal"]),
        Paragraph(f"Discount: Rs. {order.discount_amount:.2f}", styles["Normal"]),
        Paragraph(f"<b>Grand Total: Rs. {order.total_amount:.2f}</b>", styles["Heading2"]),
        Spacer(1, 12),
        Paragraph(f"Payment Method: {order.get_payment_method_display()}", styles["Normal"]),
        Paragraph(f"Payment Status: {order.get_payment_status_display()}", styles["Normal"]),
        Paragraph(f"Order Status: {order.get_order_status_display()}", styles["Normal"]),
        Spacer(1, 20),
        Paragraph("Computer-generated invoice for your Cartora demo order.", styles["Italic"])
    ])

    document.build(elements)
    pdf = buffer.getvalue()
    buffer.close()

    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="Cartora-Invoice-{order.id}.pdf"'
    return response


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
        "user_profile": __import__("accounts.models", fromlist=["CustomerProfile"]).CustomerProfile.objects.get_or_create(user=request.user)[0],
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

    order_changed = order.order_status != order_status
    payment_changed = order.payment_status != payment_status

    order.order_status = order_status
    order.payment_status = payment_status
    order.save(update_fields=["order_status", "payment_status"])

    if order_changed:
        OrderNotification.objects.create(
            user=order.user,
            order=order,
            message=f"Your order #{order.id} status is now {order.get_order_status_display()}."
        )

    if payment_changed:
        OrderNotification.objects.create(
            user=order.user,
            order=order,
            message=f"Payment status for order #{order.id} is now {order.get_payment_status_display()}."
        )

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





@login_required(login_url="/accounts/login/")
def update_profile_photo(request):
    from .models import CustomerProfile
    from PIL import Image

    if request.method != "POST":
        return redirect("profile")

    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)

    if request.POST.get("photo_action") == "remove":
        if profile.photo:
            profile.photo.delete(save=False)
            profile.photo = None
            profile.save()
        messages.success(request, "Profile photo removed.")
        return redirect("profile")

    uploaded = request.FILES.get("profile_photo")

    if not uploaded:
        messages.error(request, "Please choose an image.")
        return redirect("profile")

    if uploaded.size > 5 * 1024 * 1024:
        messages.error(request, "Image must be 5 MB or smaller.")
        return redirect("profile")

    try:
        image = Image.open(uploaded)
        if image.format not in ("JPEG", "PNG", "WEBP"):
            raise ValueError("Unsupported image format")
        image.verify()
        uploaded.seek(0)
    except Exception:
        messages.error(request, "Please upload a valid JPG, PNG or WEBP image.")
        return redirect("profile")

    if profile.photo:
        profile.photo.delete(save=False)

    profile.photo = uploaded
    profile.save()
    messages.success(request, "Profile photo updated successfully.")
    return redirect("profile")
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import CustomerAddress, CustomerProfile
from orders.models import Order, OrderNotification, OrderNotification
from shop.models import WishlistItem


@login_required(login_url="/accounts/login/")
def customer_dashboard(request):
    orders = Order.objects.filter(user=request.user).order_by("-created_at")
    profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
    context = {
        "profile_user": request.user,
        "user_profile": profile,
        "orders": orders[:5],
        "total_orders": orders.count(),
        "wishlist_count": WishlistItem.objects.filter(user=request.user).count(),
        "address_count": CustomerAddress.objects.filter(user=request.user).count(),
        "unread_count": OrderNotification.objects.filter(user=request.user, is_read=False).count(),
    }
    return render(request, "accounts/customer_dashboard.html", context)


@login_required(login_url="/accounts/login/")
def address_book(request):
    if request.method == "POST":
        action = request.POST.get("action", "save")

        if action == "delete":
            address = get_object_or_404(CustomerAddress, pk=request.POST.get("address_id"), user=request.user)
            was_default = address.is_default
            address.delete()
            if was_default:
                replacement = CustomerAddress.objects.filter(user=request.user).first()
                if replacement:
                    replacement.is_default = True
                    replacement.save(update_fields=["is_default"])
            messages.success(request, "Address deleted.")
            return redirect("address_book")

        if action == "default":
            address = get_object_or_404(CustomerAddress, pk=request.POST.get("address_id"), user=request.user)
            CustomerAddress.objects.filter(user=request.user).update(is_default=False)
            address.is_default = True
            address.save(update_fields=["is_default"])
            messages.success(request, "Default address updated.")
            return redirect("address_book")

        address_id = request.POST.get("address_id")
        address = None
        if address_id:
            address = get_object_or_404(CustomerAddress, pk=address_id, user=request.user)

        data = {
            "label": request.POST.get("label", "Home").strip()[:50] or "Home",
            "full_name": request.POST.get("full_name", "").strip(),
            "phone": request.POST.get("phone", "").strip(),
            "address_line1": request.POST.get("address_line1", "").strip(),
            "address_line2": request.POST.get("address_line2", "").strip(),
            "city": request.POST.get("city", "").strip(),
            "state": request.POST.get("state", "").strip(),
            "pincode": request.POST.get("pincode", "").strip(),
        }

        if (len(data["full_name"]) < 2 or len(data["phone"]) != 10
            or not data["phone"].isdigit() or data["phone"][0] not in "6789"
            or len(data["address_line1"]) < 5 or not data["city"]
            or not data["state"] or len(data["pincode"]) != 6
            or not data["pincode"].isdigit()):
            messages.error(request, "Please check the required fields, mobile number and PIN code.")
            return redirect("address_book")

        make_default = request.POST.get("is_default") == "on" or not CustomerAddress.objects.filter(user=request.user).exists()
        if make_default:
            CustomerAddress.objects.filter(user=request.user).update(is_default=False)

        if address:
            for key, value in data.items():
                setattr(address, key, value)
            address.is_default = make_default or address.is_default
            address.save()
            messages.success(request, "Address updated.")
        else:
            CustomerAddress.objects.create(user=request.user, **data, is_default=make_default)
            messages.success(request, "Address saved.")
        return redirect("address_book")

    addresses = CustomerAddress.objects.filter(user=request.user)
    edit_address = None
    edit_id = request.GET.get("edit")
    if edit_id:
        edit_address = get_object_or_404(CustomerAddress, pk=edit_id, user=request.user)
    return render(request, "accounts/address_book.html", {
        "addresses": addresses,
        "edit_address": edit_address,
    })


@login_required(login_url="/accounts/login/")
def customer_notifications(request):
    notifications = OrderNotification.objects.filter(user=request.user).select_related("order")
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "all":
            notifications.filter(is_read=False).update(is_read=True)
        elif action == "one":
            notification = get_object_or_404(notifications, pk=request.POST.get("notification_id"))
            notification.is_read = True
            notification.save(update_fields=["is_read"])
        return redirect("customer_notifications")
    return render(request, "accounts/notifications.html", {
        "notifications": notifications,
        "unread_count": notifications.filter(is_read=False).count(),
    })
