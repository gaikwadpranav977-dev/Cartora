
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from shop.models import Product
from orders.models import Order, OrderItem
from django.db import transaction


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
    total = 0

    for product_id, quantity in cart.items():
        product = Product.objects.filter(pk=product_id).first()

        if product:
            subtotal = product.price * quantity
            total += subtotal
            items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal,
            })

    return render(request, "cart.html", {
        "items": items,
        "total": total,
    })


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
    total = 0

    for product_id, quantity in cart.items():
        product = Product.objects.filter(pk=product_id).first()

        if product and isinstance(quantity, int) and quantity > 0:
            subtotal = product.price * quantity
            total += subtotal
            items.append({
                "product": product,
                "quantity": quantity,
                "subtotal": subtotal,
            })

    if not items:
        return redirect("cart_detail")

    if request.method == "POST":
        shipping_address = request.POST.get("shipping_address", "").strip()
        payment_method = request.POST.get("payment_method", "")

        if not shipping_address or len(shipping_address) < 10:
            return render(request, "checkout.html", {
                "items": items,
                "total": total,
                "error": "Please enter a complete delivery address.",
                "shipping_address": shipping_address,
                "payment_method": payment_method,
            })

        if payment_method not in ["cod", "online"]:
            return render(request, "checkout.html", {
                "items": items,
                "total": total,
                "error": "Please select a valid payment method.",
                "shipping_address": shipping_address,
                "payment_method": payment_method,
            })

        with transaction.atomic():
            locked_items = []
            verified_total = 0

            for product_id, quantity in cart.items():
                try:
                    product = Product.objects.select_for_update().get(pk=product_id)
                except Product.DoesNotExist:
                    return redirect("cart_detail")

                if not isinstance(quantity, int) or quantity <= 0 or quantity > product.stock:
                    return redirect("cart_detail")

                subtotal = product.price * quantity
                verified_total += subtotal
                locked_items.append((product, quantity))

            order = Order.objects.create(
                user=request.user,
                total_amount=verified_total,
                payment_method=payment_method,
                payment_status="pending",
                order_status="pending",
                shipping_address=shipping_address,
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

        request.session["cart"] = {}

        return render(request, "order_success.html", {
            "order": order,
        })

    return render(request, "checkout.html", {
        "items": items,
        "total": total,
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
