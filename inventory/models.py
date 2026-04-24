from django.db import models
from django.db import transaction
from catalog.models import Product

class Stock(models.Model):
    """
    Gestiona la cantidad disponible de un producto específico.
    """
    product = models.OneToOneField(Product, related_name='stock', on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.product.name} - {self.quantity} units"

    @classmethod
    def decrease_stock(cls, product_id, amount):
        """
        Reduce el stock de un producto atómicamente previniendo race conditions.
        Utiliza select_for_update() para bloquear el registro en base de datos.
        """
        with transaction.atomic():
            stock = cls.objects.select_for_update().get(product_id=product_id)
            if stock.quantity < amount:
                raise ValueError("Not enough stock available")
            
            stock.quantity -= amount
            stock.save()
            return stock
