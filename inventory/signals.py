from django.db.models.signals import post_save
from django.dispatch import receiver
from catalog.models import Product
from .models import Stock

@receiver(post_save, sender=Product)
def create_product_stock(sender, instance, created, **kwargs):
    """
    Crea automáticamente un registro de Stock cuando se crea un nuevo Producto.
    """
    if created:
        Stock.objects.get_or_create(product=instance)
