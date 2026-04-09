from rest_framework import serializers
from .models import Category, Product

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = '__all__'

class ProductSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source='category', write_only=True
    )
    # Mostramos el stock disponible llamando a una relación reversa (se configurará luego) o a través de un SerializerMethodField
    stock_quantity = serializers.IntegerField(source='stock.quantity', read_only=True)

    class Meta:
        model = Product
        fields = ['id', 'category', 'category_id', 'name', 'slug', 'description', 'price', 'is_active', 'created_at', 'stock_quantity']
