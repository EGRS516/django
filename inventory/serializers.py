from rest_framework import serializers
from .models import Stock


class StockSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    product_id = serializers.IntegerField(source='product.id', read_only=True)

    class Meta:
        model = Stock
        fields = ['id', 'product_id', 'product_name', 'quantity', 'updated_at']
        read_only_fields = ['id', 'product_id', 'product_name', 'updated_at']


class StockUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stock
        fields = ['quantity']
