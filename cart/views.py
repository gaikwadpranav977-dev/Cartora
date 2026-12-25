from decimal import Decimal, ROUND_HALF_UP

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.utils import timezone

from shop.models import Product
from orders.models import Order, OrderItem, Coupon
from accounts.models import CustomerAddress


def calculate_coupon(code, subtotal, lock=False):
    """Return (coupon, discount, error) after validating a coupon."""
    if not code:
        return None, Decimal("0.00"), None

    coupons = Coupon.objects
    if lock:
        coupons = coupons.select_for_update()

    coupon = coupons.filter(code__iexact=code.strip()).first()

    if not coupon:
        return None, Decimal("0.00"), "This coupon code is not valid."

    now = timezone.now()

    if not coupon.active:
        return None, Decimal("0.00"), "This coupon is currently inactive."

    if now < coupon.valid_from:
        return None, Decimal("0.00"), "This coupon is not active yet."

    if now > coupon.valid_until:
        return None, Decimal("0.00"), "This coupon has expired."

    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return None, Decimal("0.00"), "This coupon has reached its usage limit."

    if subtotal < coupon.minimum_order:
        return None, Decimal("0.00"), (
            f"Minimum order value for this coupon is ₹{coupon.minimum_order}."
        )

    if coupon.discount_value <= 0:
        return None, Decimal("0.00"), "This coupon has an invalid discount."

    if coupon.discount_type == "percent":
        if coupon.discount_value > 100:
            return None, Decimal("0.00"), "This coupon has an invalid discount."
        discount = subtotal * coupon.discount_value / Decimal("100")
    elif coupon.discount_type == "fixed":
        discount = coupon.discount_value
    else:
        return None, Decimal("0.00"), "This coupon has an invalid discount."

    discount = min(discount, subtotal).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    return coupon, discount, None


def add_to_cart(request, pk):
    product = get_object_or_404(Product, pk=pk)

    if request.method == "POST" and product.stock > 0:
        try:
            quantity = int(request.POST.get("quantity", 1))
        except (ValueError, TypeError):
            quantity = 0

        cart = request.session.get("cart", {})
        product_id = str(product.id)
        current_quantity = cart.get(product_id, 0)

        if quantity > 0 and current_quantity + quantity <= product.stock:
            cart[product_id] = current_quantity + quantity
            request.session["cart"] = cart

    return redirect("cart_detail")


def cart_detail(request):
    cart = request.session.get("cart", {})
    items = []
    subtotal = Decimal("0.00")

    for product_id, quantity in cart.items():
        product = Product.objects.filter(pk=product_id).first()

        if product and isinstance(quantity, int) and quantity > 0:
            item_subtotal = product.price * quantity
            subtotal += item_subtotal
            items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": item_subtotal,
            })

    coupon_code = request.session.get("coupon_code", "")
    coupon, discount, coupon_error = calculate_coupon(coupon_code, subtotal)

    if coupon_error:
        request.session.pop("coupon_code", None)
        coupon_code = ""
        discount = Decimal("0.00")

    total = subtotal - discount

    return render(request, "cart.html", {
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "coupon_code": coupon_code,
        "coupon_error": coupon_error,
        "coupon_applied": bool(coupon and not coupon_error),
        "coupon_message": request.session.pop("coupon_message", ""),
        "coupon_message_type": request.session.pop("coupon_message_type", ""),
    })


def apply_coupon(request):
    if request.method == "POST":
        code = request.POST.get("coupon_code", "").strip().upper()

        if not code:
            request.session.pop("coupon_code", None)
            request.session["coupon_message"] = "Please enter a coupon code."
            request.session["coupon_message_type"] = "error"
            return redirect("cart_detail")

        cart = request.session.get("cart", {})
        subtotal = Decimal("0.00")

        for product_id, quantity in cart.items():
            product = Product.objects.filter(pk=product_id).first()
            if product and isinstance(quantity, int) and quantity > 0:
                subtotal += product.price * quantity

        coupon, discount, error = calculate_coupon(code, subtotal)

        if error:
            request.session["coupon_message"] = error
            request.session["coupon_message_type"] = "error"
        else:
            request.session["coupon_code"] = coupon.code
            request.session["coupon_message"] = (
                f"Coupon {coupon.code} applied. You save ₹{discount}."
            )
            request.session["coupon_message_type"] = "success"

    return redirect("cart_detail")


def remove_coupon(request):
    if request.method == "POST":
        request.session.pop("coupon_code", None)
        request.session["coupon_message"] = "Coupon removed."
        request.session["coupon_message_type"] = "success"

    return redirect("cart_detail")


def update_cart(request, pk):
    if request.method == "POST":
        cart = request.session.get("cart", {})
        product = get_object_or_404(Product, pk=pk)
        product_id = str(product.id)
        action = request.POST.get("action")

        if product_id in cart:
            if action == "increase" and cart[product_id] < product.stock:
                cart[product_id] += 1
            elif action == "decrease":
                cart[product_id] -= 1
                if cart[product_id] <= 0:
                    del cart[product_id]

        request.session["cart"] = cart

    return redirect("cart_detail")


def remove_from_cart(request, pk):
    if request.method == "POST":
        cart = request.session.get("cart", {})
        cart.pop(str(pk), None)
        request.session["cart"] = cart

    return redirect("cart_detail")


@login_required(login_url="/accounts/login/")
def checkout(request):
    cart = request.session.get("cart", {})
    items = []
    subtotal = Decimal("0.00")

    for product_id, quantity in cart.items():
        product = Product.objects.filter(pk=product_id).first()

        if product and isinstance(quantity, int) and quantity > 0:
            item_subtotal = product.price * quantity
            subtotal += item_subtotal
            items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": item_subtotal,
            })

    if not items:
        return redirect("cart_detail")

    coupon_code = request.session.get("coupon_code", "")
    coupon, discount, coupon_error = calculate_coupon(coupon_code, subtotal)

    if coupon_error:
        request.session.pop("coupon_code", None)
        coupon_code = ""
        discount = Decimal("0.00")

    total = subtotal - discount

    saved_addresses = CustomerAddress.objects.filter(user=request.user)
    selected_address_id = ""

    form_data = {
        "customer_name": request.user.get_full_name(),
        "customer_phone": "",
        "customer_email": request.user.email,
        "address_line1": "",
        "address_line2": "",
        "city": "",
        "state": "",
        "pincode": "",
        "delivery_instructions": "",
        "payment_method": "",
    }

    if request.method != "POST":
        default_address = saved_addresses.filter(is_default=True).first()
        if default_address:
            form_data.update({
                "customer_name": default_address.full_name,
                "customer_phone": default_address.phone,
                "address_line1": default_address.address_line1,
                "address_line2": default_address.address_line2,
                "city": default_address.city,
                "state": default_address.state,
                "pincode": default_address.pincode,
            })
            selected_address_id = str(default_address.pk)

    if request.method == "POST":
        for field in form_data:
            form_data[field] = request.POST.get(field, "").strip()

        selected_address_id = request.POST.get("saved_address_id", "").strip()

        if selected_address_id:
            selected_address = saved_addresses.filter(pk=selected_address_id).first()

            if not selected_address:
                return render(request, "checkout.html", {
                    "items": items,
                    "subtotal": subtotal,
                    "discount": discount,
                    "total": total,
                    "coupon_code": coupon_code,
                    "saved_addresses": saved_addresses,
                    "selected_address_id": selected_address_id,
                    "error": "That saved address is not available in your account.",
                    **form_data,
                })

            form_data.update({
                "customer_name": selected_address.full_name,
                "customer_phone": selected_address.phone,
                "address_line1": selected_address.address_line1,
                "address_line2": selected_address.address_line2,
                "city": selected_address.city,
                "state": selected_address.state,
                "pincode": selected_address.pincode,
            })

        customer_name = form_data["customer_name"]
        customer_phone = form_data["customer_phone"]
        customer_email = form_data["customer_email"]
        address_line1 = form_data["address_line1"]
        address_line2 = form_data["address_line2"]
        city = form_data["city"]
        state = form_data["state"]
        pincode = form_data["pincode"]
        delivery_instructions = form_data["delivery_instructions"]
        payment_method = form_data["payment_method"]

        error = None

        if len(customer_name) < 2:
            error = "Please enter your full name."
        elif len(customer_phone) != 10 or not customer_phone.isdigit() or customer_phone[0] not in "6789":
            error = "Please enter a valid 10-digit Indian mobile number."
        elif not customer_email or "@" not in customer_email:
            error = "Please enter a valid email address."
        else:
            from django.core.validators import validate_email
            from django.core.exceptions import ValidationError

            try:
                validate_email(customer_email)
            except ValidationError:
                error = "Please enter a valid email address."

        if not error and len(address_line1) < 5:
            error = "Please enter your house number and street."
        elif not error and not city:
            error = "Please enter your city."
        elif not error and not state:
            error = "Please enter your state."
        elif not error and (len(pincode) != 6 or not pincode.isdigit()):
            error = "Please enter a valid 6-digit PIN code."
        elif not error and payment_method not in ["cod", "online"]:
            error = "Please select a valid payment method."

        if error:
            return render(request, "checkout.html", {
                "items": items,
                "subtotal": subtotal,
                "discount": discount,
                "total": total,
                "coupon_code": coupon_code,
                "saved_addresses": saved_addresses,
                "selected_address_id": selected_address_id,
                "error": error,
                **form_data,
            })

        shipping_address = ", ".join(
            part for part in [
                address_line1,
                address_line2,
                city,
                state,
                pincode,
            ] if part
        )

        with transaction.atomic():
            locked_items = []
            verified_subtotal = Decimal("0.00")

            for product_id, quantity in cart.items():
                try:
                    product = Product.objects.select_for_update().get(pk=product_id)
                except Product.DoesNotExist:
                    return redirect("cart_detail")

                if not isinstance(quantity, int) or quantity <= 0 or quantity > product.stock:
                    return redirect("cart_detail")

                item_subtotal = product.price * quantity
                verified_subtotal += item_subtotal
                locked_items.append((product, quantity))

            locked_coupon = None
            verified_discount = Decimal("0.00")
            current_coupon_code = request.session.get("coupon_code", "")

            if current_coupon_code:
                locked_coupon, verified_discount, coupon_error = calculate_coupon(
                    current_coupon_code, verified_subtotal, lock=True
                )

                if coupon_error:
                    return render(request, "checkout.html", {
                        "items": items,
                        "subtotal": verified_subtotal,
                        "discount": Decimal("0.00"),
                        "total": verified_subtotal,
                        "coupon_code": "",
                        "saved_addresses": saved_addresses,
                        "selected_address_id": selected_address_id,
                        "error": (
                            "Your coupon is no longer valid: "
                            + coupon_error
                            + " Please return to your bag and review your order."
                        ),
                        **form_data,
                    })

            verified_total = verified_subtotal - verified_discount

            order = Order.objects.create(
                user=request.user,
                total_amount=verified_total,
                payment_method=payment_method,
                payment_status="pending",
                order_status="pending",
                shipping_address=shipping_address,
                customer_name=customer_name,
                customer_phone=customer_phone,
                customer_email=customer_email,
                address_line1=address_line1,
                address_line2=address_line2,
                city=city,
                state=state,
                pincode=pincode,
                delivery_instructions=delivery_instructions,
                coupon_code=locked_coupon.code if locked_coupon else "",
                discount_amount=verified_discount,
            )

            for product, quantity in locked_items:
                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=product.price,
                )
                product.stock -= quantity
                product.save(update_fields=["stock"])

            if locked_coupon:
                locked_coupon.used_count += 1
                locked_coupon.save(update_fields=["used_count"])

        request.session["cart"] = {}
        request.session.pop("coupon_code", None)

        return render(request, "order_success.html", {
            "order": order,
        })

    return render(request, "checkout.html", {
        "items": items,
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "coupon_code": coupon_code,
        "saved_addresses": saved_addresses,
        "selected_address_id": selected_address_id,
        **form_data,
    })


@login_required(login_url="/accounts/login/")
def demo_payment(request, pk):
    if request.method == "POST":
        result = request.POST.get("result")

        if result not in ["success", "failure"]:
            return redirect("demo_payment", pk=pk)

        with transaction.atomic():
            order = get_object_or_404(
                Order.objects.select_for_update(),
                pk=pk,
                user=request.user
            )

            if order.payment_method != "online":
                return redirect("cart_detail")

            if order.payment_status == "paid":
                return render(request, "demo_payment_result.html", {
                    "order": order,
                })

            if result == "failure":
                if not order.stock_restored:
                    for item in order.items.all():
                        product = Product.objects.select_for_update().get(
                            pk=item.product_id
                        )
                        product.stock += item.quantity
                        product.save(update_fields=["stock"])

                    order.stock_restored = True

                order.payment_status = "failed"
                order.save(update_fields=["payment_status", "stock_restored"])

            elif result == "success":
                if order.stock_restored:
                    locked_items = []

                    for item in order.items.all():
                        product = Product.objects.select_for_update().get(
                            pk=item.product_id
                        )

                        if product.stock < item.quantity:
                            return render(request, "demo_payment.html", {
                                "order": order,
                                "error": (
                                    f"Insufficient stock for {product.name}. "
                                    "Please contact the administrator."
                                ),
                            })

                        locked_items.append((product, item.quantity))

                    for product, quantity in locked_items:
                        product.stock -= quantity
                        product.save(update_fields=["stock"])

                    order.stock_restored = False

                order.payment_status = "paid"
                order.order_status = "confirmed"
                order.save(update_fields=[
                    "payment_status",
                    "order_status",
                    "stock_restored",
                ])

        return render(request, "demo_payment_result.html", {
            "order": order,
        })

    order = get_object_or_404(Order, pk=pk, user=request.user)

    if order.payment_method != "online":
        return redirect("cart_detail")

    return render(request, "demo_payment_result.html" if order.payment_status == "paid" else "demo_payment.html", {
        "order": order,
    })
