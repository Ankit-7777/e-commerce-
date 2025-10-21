import logging
from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.permissions import BasePermission, SAFE_METHODS
from rest_framework.decorators import action
from rest_framework_simplejwt.authentication import JWTAuthentication
from store.models import Product, OrderItem
from store.serializers import ProductSerializer
from store.utils.pagination import MyPageNumberPagination
from store.utils.cache import get_cache_key, set_to_cache, get_from_cache, delete_cache

from rest_framework.exceptions import ValidationError



logger = logging.getLogger(__name__)

# -------------------------
# Custom Permissions
# -------------------------
class IsSuperAdminOrReadOnly(BasePermission):
    """
    - SuperAdmins can perform all actions.
    - Authenticated users & public can only perform safe methods: GET, HEAD, OPTIONS.
    """
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated and request.user.is_superuser)


# -------------------------
# Product ViewSet
# -------------------------
class ProductViewSet(viewsets.ModelViewSet):
    """
    ProductViewSet:
    - CRUD operations
    - Search & filters
    - Caching with query-based keys
    - Pagination
    - Soft delete / recover / hard delete
    - Friendly error messages
    - Stock management with logs
    """
    queryset = Product.objects.select_related('category').all()
    serializer_class = ProductSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsSuperAdminOrReadOnly]
    pagination_class = MyPageNumberPagination

    # -------------------------
    # Generate cache key
    # -------------------------
    def get_cache_key_from_request(self, request):
        return get_cache_key('product_list', **request.GET.dict())

    # -------------------------
    # List products with cache & filters
    # -------------------------
    def list(self, request, *args, **kwargs):
        try:
            query_params = request.GET.dict()
            cache_key = get_cache_key('product_list_superadmin' if request.user.is_authenticated and request.user.is_superuser else 'product_list_public', **query_params)
            cached_data = get_from_cache(cache_key)
            if cached_data:
                return Response({"message": "Products retrieved (from cache).", "data": cached_data})

            queryset = self.get_queryset()
            # Exclude deleted products for non-superusers
            if not request.user.is_authenticated or not request.user.is_superuser:
                queryset = queryset.filter(is_deleted=False)

            # Apply filters
            category = request.GET.get('category')
            min_price = request.GET.get('min_price')
            max_price = request.GET.get('max_price')
            in_stock = request.GET.get('in_stock')

            if category:
                queryset = queryset.filter(category__name__icontains=category)
            if min_price:
                queryset = queryset.filter(price__gte=min_price)
            if max_price:
                queryset = queryset.filter(price__lte=max_price)
            if in_stock == "true":
                queryset = queryset.filter(stock__gt=0)

            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page if page else queryset, many=True)
            data = serializer.data

            # Cache for public & superadmin separately
            set_to_cache(cache_key, data)

            return self.get_paginated_response(data) if page else Response({"data": data}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to list products: {str(e)}")
            return Response({"error": "Failed to retrieve products."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Retrieve product
    # -------------------------
    def retrieve(self, request, *args, **kwargs):
        try:
            product = self.get_object()
            if product.is_deleted and (not request.user.is_authenticated or not request.user.is_superuser):
                return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
            serializer = self.get_serializer(product)
            return Response({"message": "Product retrieved successfully.", "data": serializer.data}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to retrieve product: {str(e)}")
            return Response({"error": "Failed to retrieve product."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Create product
    # -------------------------
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
            serializer.save()
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            return Response({"message": "Product created successfully.", "data": serializer.data}, status=status.HTTP_201_CREATED)
        except ValidationError as ve:
            return Response({"error": ve.detail}, status=status.HTTP_400_BAD_REQUEST)
    # -------------------------
    # Update product
    # -------------------------
    @transaction.atomic
    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop('partial', False)
            product = self.get_object()
            serializer = self.get_serializer(product, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            serializer.save()
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            return Response({"message": "Product updated successfully.", "data": serializer.data}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to update product: {str(e)}")
            return Response({"error": "Failed to update product."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Soft delete product
    # -------------------------
    @transaction.atomic
    @action(detail=True, methods=['DELETE'])
    def soft_delete(self, request, pk=None):
        try:
            product = self.get_object()
            if OrderItem.objects.filter(product=product, order__status__in=['pending','processing','shipped']).exists():
                return Response({"error": "Cannot delete product linked to active orders."}, status=status.HTTP_400_BAD_REQUEST)
            product.is_deleted = True
            product.save(update_fields=['is_deleted'])
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            return Response({"message": "Product soft-deleted successfully."}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Soft delete failed: {str(e)}")
            return Response({"error": "Failed to soft-delete product."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Recover product
    # -------------------------
    @transaction.atomic
    @action(detail=True, methods=['POST'])
    def recover(self, request, pk=None):
        try:
            product = Product.objects.filter(id=pk, is_deleted=True).first()
            if not product:
                return Response({"error": "Product not found or not deletable."}, status=status.HTTP_404_NOT_FOUND)
            product.is_deleted = False
            product.save(update_fields=['is_deleted'])
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            return Response({"message": "Product recovered successfully.", "data": ProductSerializer(product).data}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Recover failed: {str(e)}")
            return Response({"error": "Failed to recover product."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Hard delete product
    # -------------------------
    @transaction.atomic
    @action(detail=True, methods=['DELETE'])
    def hard_delete(self, request, pk=None):
        try:
            product = self.get_object()
            if OrderItem.objects.filter(product=product).exists():
                return Response({"error": "Cannot hard-delete product linked to any order."}, status=status.HTTP_400_BAD_REQUEST)
            product.delete()
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            return Response({"message": "Product permanently deleted."}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Hard delete failed: {str(e)}")
            return Response({"error": "Failed to hard-delete product."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Search products
    # -------------------------
    @action(detail=False, methods=['GET'])
    def search(self, request):
        try:
            query = request.GET.get('query', '').strip()
            category = request.GET.get('category')
            min_price = request.GET.get('min_price')
            max_price = request.GET.get('max_price')
            in_stock = request.GET.get('in_stock')

            queryset = self.get_queryset()
            if not request.user.is_authenticated or not request.user.is_superuser:
                queryset = queryset.filter(is_deleted=False)

            if query:
                queryset = queryset.filter(Q(name__icontains=query) | Q(description__icontains=query))
            if category:
                queryset = queryset.filter(category__name__icontains=category)
            if min_price:
                queryset = queryset.filter(price__gte=min_price)
            if max_price:
                queryset = queryset.filter(price__lte=max_price)
            if in_stock == "true":
                queryset = queryset.filter(stock__gt=0)

            if not queryset.exists():
                return Response({"message": "No products found matching criteria."}, status=status.HTTP_404_NOT_FOUND)

            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page if page else queryset, many=True)
            return self.get_paginated_response(serializer.data) if page else Response({
                "message": f"Found {queryset.count()} products matching criteria.",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Product search failed: {str(e)}")
            return Response({"error": "Failed to search products."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # -------------------------
    # Automatic stock management
    # -------------------------
    @transaction.atomic
    def decrement_stock(self, product_id, quantity):
        try:
            product = Product.objects.select_for_update().get(id=product_id)
            if product.stock < quantity:
                logger.warning(f"Insufficient stock for {product.name}")
                return {"error": f"Insufficient stock for {product.name}"}
            product.stock -= quantity
            product.save(update_fields=['stock'])
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            logger.info(f"Stock decremented for {product.name}. New stock: {product.stock}")
            return {"message": f"Stock decremented. New stock: {product.stock}"}
        except Product.DoesNotExist:
            logger.error(f"Product not found with id {product_id}")
            return {"error": "Product not found."}
        except Exception as e:
            logger.error(f"Failed to decrement stock: {str(e)}")
            return {"error": "Failed to decrement stock."}

    @transaction.atomic
    def increment_stock(self, product_id, quantity):
        try:
            product = Product.objects.select_for_update().get(id=product_id)
            product.stock += quantity
            product.save(update_fields=['stock'])
            delete_cache('product_list_public')
            delete_cache('product_list_superadmin')
            logger.info(f"Stock incremented for {product.name}. New stock: {product.stock}")
            return {"message": f"Stock incremented. New stock: {product.stock}"}
        except Product.DoesNotExist:
            logger.error(f"Product not found with id {product_id}")
            return {"error": "Product not found."}
        except Exception as e:
            logger.error(f"Failed to increment stock: {str(e)}")
            return {"error": "Failed to increment stock."}
