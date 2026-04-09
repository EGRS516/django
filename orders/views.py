from rest_framework import viewsets, mixins, status, serializers
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.decorators import action
from django.db import transaction
from catalog.models import Product
from inventory.models import Stock
from .models import Order, OrderItem, Coupon
from users.permissions import IsCustomer
from decimal import Decimal
from .serializers import OrderSerializer, CheckoutSerializer

class OrderViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        # Customers ven sus ordenes, managers/admins ven todas
        if self.request.user.is_manager():
            return Order.objects.all()
        return Order.objects.filter(user=self.request.user)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """
        Endpoint critico: Crea una orden, valida stock atomicamente con select_for_update(),
        calcula totales, y aplica cupones, evitando concurrencia de carrera.
        """
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        
        user = request.user
        items_data = data.get('items', [])
        coupon_code = data.get('coupon_code')
        
        # 1. Validar cupon (con select_for_update preferiblemente si queremos límite de uso estricto, 
        # pero asumimos validación general primero)
        coupon = None
        if coupon_code:
            try:
                # Bloqueamos el cupon para evitar que sobrepase su limite concurrentemente
                coupon = Coupon.objects.select_for_update().get(code=coupon_code)
                if not coupon.is_valid():
                    raise serializers.ValidationError({"detail": "Coupon expired or usage limit reached."})
            except Coupon.DoesNotExist:
                raise serializers.ValidationError({"detail": "Invalid coupon code."})


        # 2. Crear orden base vacía
        order = Order.objects.create(user=user, coupon=coupon)
        total_monto = Decimal('0.00')
        
        # 3. Iterar items, rebajar inventario atómicamente y crear OrderItems
        # Fetch all needed products at once to avoid N+1 queries inside the loop
        product_ids = [item.get('product_id') for item in items_data]
        products_map = {
            p.id: p for p in Product.objects.filter(id__in=product_ids).select_related('stock')
        }

        for item in items_data:
            product_id = item.get('product_id')
            qty = int(item.get('quantity', 1))

            # Decrease stock safely with row lock!
            try:
                Stock.decrease_stock(product_id=product_id, amount=qty)
            except ValueError as e:
                # Esta excepcion DEBE propagarse o lanzar otra para que @transaction.atomic haga ROLLBACK
                raise serializers.ValidationError({"detail": f"Error on product {product_id}: {str(e)}"})
            except Stock.DoesNotExist:
                raise serializers.ValidationError({"detail": f"Product or stock {product_id} unexistent"})

            prod = products_map.get(product_id)
            if prod is None:
                raise serializers.ValidationError({"detail": f"Product {product_id} not found"})

            OrderItem.objects.create(
                order=order,
                product=prod,
                quantity=qty,
                price_at_purchase=prod.price
            )
            total_monto += (prod.price * qty)

        # 4. Aplicar descuento de cupón y grabar usos
        if coupon:
            discount = total_monto * (coupon.discount_percentage / Decimal('100.0'))
            total_monto -= discount
            coupon.current_uses += 1
            coupon.save()

        # 5. Finalizar Orden
        order.total_amount = total_monto
        order.status = Order.Status.COMPLETED
        order.save()
        
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)
