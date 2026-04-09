from rest_framework import serializers
from .models import Order


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = '__all__'
        read_only_fields = ('user', 'total_amount', 'status', 'coupon')


class CheckoutSerializer(serializers.Serializer):
    items = serializers.ListField(
        child=serializers.DictField()
    )
    coupon_code = serializers.CharField(required=False, max_length=50)
