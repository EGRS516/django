from rest_framework import viewsets, permissions, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view

from .models import Stock
from .serializers import StockSerializer, StockUpdateSerializer
from catalog.models import Product


class IsAdminOrManager(permissions.BasePermission):
    """Allow access only to admin users or users with the 'manager' role."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.is_staff or getattr(request.user, 'role', None) == 'manager'


@extend_schema_view(
    list=extend_schema(summary='List all stock entries', tags=['Inventory']),
    retrieve=extend_schema(summary='Retrieve stock for a specific product', tags=['Inventory']),
    update=extend_schema(summary='Update stock quantity', tags=['Inventory']),
    partial_update=extend_schema(summary='Partially update stock quantity', tags=['Inventory']),
    by_product=extend_schema(summary='Get stock by product ID', tags=['Inventory']),
)
class StockViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing product stock.

    - list: Returns all stock entries (admin/manager only).
    - retrieve: Returns stock for a specific Stock record by ID.
    - update/partial_update: Updates the stock quantity (admin/manager only).
    - by_product: Returns stock for a specific product by product ID.
    """
    queryset = Stock.objects.select_related('product').all()
    serializer_class = StockSerializer
    http_method_names = ['get', 'put', 'patch', 'head', 'options']

    def get_permissions(self):
        if self.action in ['list', 'update', 'partial_update']:
            return [IsAdminOrManager()]
        # retrieve and by_product are accessible to any authenticated user
        return [permissions.IsAuthenticated()]

    def get_serializer_class(self):
        if self.action in ['update', 'partial_update']:
            return StockUpdateSerializer
        return StockSerializer

    @action(detail=False, methods=['get'], url_path='product/(?P<product_id>[^/.]+)')
    def by_product(self, request, product_id=None):
        """Return the stock entry for a given product ID."""
        product = get_object_or_404(Product, pk=product_id)
        stock = get_object_or_404(Stock, product=product)
        serializer = StockSerializer(stock)
        return Response(serializer.data)
