
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Product, CartItem
from django.db import transaction
from django.db.models import F
from .models import Order, OrderItem


def home(request):
    products = Product.objects.all()
    return render(request, 'store/home.html', {'products': products})


def products(request):
    products = Product.objects.all()
    return render(request, 'store/products.html', {'products': products})


def product_detail(request, id):
    product = get_object_or_404(Product, id=id)
    return render(request, 'store/product_detail.html', {'product': product})



@login_required
def add_to_cart(request, id):
    product = get_object_or_404(Product, id=id)

    if product.stock <= 0:
        messages.error(request, f'{product.name} is out of stock.')
        return redirect('product_detail', id=product.id)

    cart_item, created = CartItem.objects.get_or_create(
        user=request.user,
        product=product,
        defaults={'quantity': 1}
    )

    if not created:
        if cart_item.quantity >= product.stock:
            messages.error(
                request,
                f'Only {product.stock} units of {product.name} are available.'
            )
            return redirect('cart')

        cart_item.quantity += 1
        cart_item.save()

    messages.success(request, f'{product.name} added to your cart.')
    return redirect('cart')

    return redirect('cart')


@login_required
def cart(request):
    cart_items = CartItem.objects.filter(user=request.user)
    total = sum(item.subtotal for item in cart_items)

    return render(request, 'store/cart.html', {
        'cart_items': cart_items,
        'total': total
    })


@login_required
def remove_from_cart(request, id):
    cart_item = get_object_or_404(
        CartItem, id=id, user=request.user
    )
    cart_item.delete()
    return redirect('cart')


@login_required

@login_required
def update_cart(request, id, action):
    item = get_object_or_404(
        CartItem, id=id, user=request.user
    )

    if action == 'increase':
        available = Product.objects.filter(
            id=item.product_id,
            stock__gte=item.quantity + 1
        ).exists()

        if available:
            item.quantity += 1
            item.save()
        else:
            messages.error(
                request,
                f'Only {item.product.stock} units of {item.product.name} are available.'
            )

    elif action == 'decrease':
        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            item.delete()

    return redirect('cart')

@login_required
def checkout(request):
    if request.method != 'POST':
        return redirect('cart')

    with transaction.atomic():
        cart_items = list(
            CartItem.objects.filter(user=request.user).select_related('product')
        )

        if not cart_items:
            messages.error(request, 'Your cart is empty.')
            return redirect('cart')

        for item in cart_items:
            updated = Product.objects.filter(
                id=item.product_id,
                stock__gte=item.quantity
            ).update(stock=F('stock') - item.quantity)

            if updated == 0:
                transaction.set_rollback(True)
                messages.error(
                    request,
                    f'Not enough stock for {item.product.name}. '
                    'Your cart has been kept unchanged.'
                )
                return redirect('cart')

        total = sum(item.subtotal for item in cart_items)

        order = Order.objects.create(
            user=request.user,
            total_amount=total,
            status='Placed'
        )

        for item in cart_items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                quantity=item.quantity,
                price=item.product.price
            )

        CartItem.objects.filter(user=request.user).delete()
        list(messages.get_messages(request))
        messages.success(request, f'Order #{order.id} placed successfully!')
        return redirect('my_orders')


@login_required
def cancel_order(request, id):
    if request.method != 'POST':
        return redirect('my_orders')

    with transaction.atomic():
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=id,
            user=request.user
        )

        if order.status != 'Placed':
            messages.error(request, 'This order cannot be cancelled.')
            return redirect('my_orders')

        for item in order.items.all():
            product = Product.objects.select_for_update().get(
                id=item.product_id
            )
            product.stock += item.quantity
            product.save(update_fields=['stock'])

        order.status = 'Cancelled'
        order.save(update_fields=['status'])

    messages.success(request, f'Order #{order.id} cancelled successfully.')
    return redirect('my_orders')

@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).order_by('-created_at')

    return render(request, 'store/my_orders.html', {
        'orders': orders
    })
    
def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(
                request,
                'Account created successfully! You can now log in.'
            )
            return redirect('login')
    else:
        form = UserCreationForm()

    return render(
        request,
        'registration/register.html',
        {'form': form}
    )
