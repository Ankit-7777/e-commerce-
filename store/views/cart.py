from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from store.models import Cart, CartItem, Product
from store.serializers import CartSerializer, CartItemSerializer
from store.utils.pagination import MyPageNumberPagination
from django.db.models import Q


class CartViewSet(viewsets.ModelViewSet):
    serializer_class = CartSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    pagination_class = MyPageNumberPagination

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page else Response({
            "message": "Carts retrieved successfully.",
            "data": serializer.data
        }, status=status.HTTP_200_OK)

    def retrieve(self, request, *args, **kwargs):
        cart = self.get_object()
        serializer = self.get_serializer(cart)
        return Response({"message": "Cart retrieved successfully.", "data": serializer.data}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['GET'])
    def my_cart(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = self.get_serializer(cart)
        return Response({"message": "User cart retrieved successfully.", "data": serializer.data}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['POST'])
    def add_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        serializer = CartItemSerializer(data=request.data)
        if serializer.is_valid():
            product = serializer.validated_data['product']
            quantity = serializer.validated_data['quantity']

            if product.stock < quantity:
                return Response({"error": f"Only {product.stock} units of {product.name} available."}, status=status.HTTP_400_BAD_REQUEST)

            cart_item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={'quantity': quantity})
            if not created:
                cart_item.quantity += quantity
                if cart_item.quantity > product.stock:
                    return Response({"error": f"Cannot exceed {product.stock} units for {product.name}."}, status=status.HTTP_400_BAD_REQUEST)
                cart_item.save()

            return Response({"message": "Item added to cart", "data": CartSerializer(cart).data}, status=status.HTTP_201_CREATED)
        return Response({"error": serializer.errors}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

    @action(detail=False, methods=['PATCH'])
    def update_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get('id')
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            serializer = CartItemSerializer(cart_item, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)

            if serializer.validated_data.get('quantity') and serializer.validated_data['quantity'] > cart_item.product.stock:
                return Response({"error": f"Cannot exceed {cart_item.product.stock} units for {cart_item.product.name}."}, status=status.HTTP_400_BAD_REQUEST)

            serializer.save()
            return Response({"message": "Cart item updated", "data": CartSerializer(cart).data}, status=status.HTTP_200_OK)
        except CartItem.DoesNotExist:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['DELETE'])
    def remove_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get('id')
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.is_deleted = True
            cart_item.save()
            return Response({"message": "Item removed from cart", "data": CartSerializer(cart).data}, status=status.HTTP_200_OK)
        except CartItem.DoesNotExist:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['DELETE'])
    def clear_cart(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart.items.update(is_deleted=True)
        return Response({"message": "Cart cleared", "data": CartSerializer(cart).data}, status=status.HTTP_200_OK)

    @action(detail=False, methods=['POST'])
    def recover_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get('id')
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.is_deleted = False
            cart_item.save()
            return Response({"message": "Cart item recovered", "data": CartSerializer(cart).data}, status=status.HTTP_200_OK)
        except CartItem.DoesNotExist:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['DELETE'])
    def hard_delete_item(self, request):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        item_id = request.data.get('id')
        try:
            cart_item = CartItem.objects.get(id=item_id, cart=cart)
            cart_item.delete()
            return Response({"message": "Cart item permanently deleted", "data": CartSerializer(cart).data}, status=status.HTTP_200_OK)
        except CartItem.DoesNotExist:
            return Response({"error": "Cart item not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['GET'])
    def search_items(self, request):
        query = request.GET.get('query', '').strip()
        cart, _ = Cart.objects.get_or_create(user=request.user)
        if not query:
            return Response({"error": "Query parameter is required"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        queryset = cart.items.filter(
            Q(product__name__icontains=query) |
            Q(product__description__icontains=query),
            is_deleted=False
        )
        serializer = CartItemSerializer(queryset, many=True)
        return Response({
            "message": f"Found {queryset.count()} items matching the search criteria.",
            "data": serializer.data
        }, status=status.HTTP_200_OK)


