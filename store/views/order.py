import logging
from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework.exceptions import ValidationError

from store.models import Order, OrderItem, Cart, Product, Address
from store.serializers import OrderSerializer, OrderCreateSerializer
from store.utils.pagination import MyPageNumberPagination

logger = logging.getLogger(__name__)


class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    pagination_class = MyPageNumberPagination

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user, is_deleted=False)
            .prefetch_related("items__product")
            .select_related("address")
        )

    def get_serializer_class(self):
        if self.action in ["create"]:
            return OrderCreateSerializer
        return OrderSerializer

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page if page else queryset, many=True)
            return self.get_paginated_response(serializer.data) if page else Response(
                {"message": "Orders retrieved successfully.", "data": serializer.data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.error(f"Failed to list orders: {str(e)}")
            return Response(
                {"error": "Failed to retrieve orders."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def retrieve(self, request, *args, **kwargs):
        try:
            order = self.get_object()
            serializer = self.get_serializer(order)
            return Response(
                {"message": "Order retrieved successfully.", "data": serializer.data},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            logger.error(f"Failed to retrieve order: {str(e)}")
            return Response(
                {"error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        try:
            user = request.user
            serializer = self.get_serializer(data=request.data, context={"request": request})

            try:
                serializer.is_valid(raise_exception=True)
            except ValidationError as ve:
                return Response({"error": ve.detail}, status=status.HTTP_400_BAD_REQUEST)

            address = serializer.validated_data["address"]
            items_data = serializer.validated_data.get("items", [])

            # fallback to cart items if no manual items provided
            if not items_data:
                cart = Cart.objects.filter(user=user).first()
                if not cart or not cart.items.exists():
                    return Response({"error": "Your cart is empty."}, status=status.HTTP_400_BAD_REQUEST)
                items_data = [{"product": item.product.id, "quantity": item.quantity} for item in cart.items.all()]
                clear_cart = True
            else:
                clear_cart = False  # manual items sent, don't clear cart automatically

            # create order
            order = Order.objects.create(user=user, address=address)
            total_amount = 0

            for item in items_data:
                product = Product.objects.get(id=item['product'])
                quantity = item.get('quantity', 1)
                if quantity > product.stock:
                    return Response(
                        {"error": f"Insufficient stock for {product.name}."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=product.price
                )

                product.stock -= quantity
                product.save(update_fields=["stock"])
                total_amount += product.price * quantity

            order.total_amount = total_amount
            order.save(update_fields=['total_amount'])

            if clear_cart:
                cart.items.all().delete()

            logger.info(f"Order {order.id} created successfully by {user.email}.")
            return Response(
                {"message": "Order placed successfully.", "data": OrderSerializer(order).data},
                status=status.HTTP_201_CREATED
            )

        except ValidationError as ve:
            return Response({"error": ve.detail}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Failed to create order: {str(e)}")
            return Response(
                {"error": "Something went wrong while placing the order."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


    @action(detail=True, methods=["PATCH"])
    def update_status(self, request, pk=None):
        order = self.get_object()
        new_status = request.data.get("status")

        if not new_status or new_status not in dict(Order.STATUS_CHOICES).keys():
            return Response(
                {"error": "Invalid or missing order status."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if order.status in ["cancelled", "delivered"]:
            return Response(
                {"error": f"Cannot update order with status '{order.status}'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.status = new_status
        order.save(update_fields=["status"])
        logger.info(f"Order {order.id} status updated to {new_status}.")
        return Response(
            {
                "message": "Order status updated successfully.",
                "data": OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["POST"])
    def cancel_order(self, request, pk=None):
        order = self.get_object()
        if order.status == "delivered":
            return Response(
                {"error": "Cannot cancel a delivered order."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        order.status = "cancelled"
        order.save(update_fields=["status"])
        logger.info(f"Order {order.id} cancelled by user {request.user.email}.")
        return Response(
            {
                "message": "Order cancelled successfully.",
                "data": OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["GET"])
    def search(self, request):
        query = request.GET.get("query", "").strip()
        status_filter = request.GET.get("status", "").strip().lower()
        queryset = self.get_queryset()

        if query:
            queryset = queryset.filter(
                Q(items__product__name__icontains=query)
                | Q(address__street__icontains=query)
                | Q(address__city__icontains=query)
            ).distinct()

        if status_filter:
            queryset = queryset.filter(status=status_filter)

        if not queryset.exists():
            return Response(
                {"message": "No orders found for the given criteria."},
                status=status.HTTP_404_NOT_FOUND,
            )

        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page else Response(
            {
                "message": f"Found {queryset.count()} orders matching your criteria.",
                "data": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["DELETE"])
    def soft_delete(self, request, pk=None):
        order = self.get_object()
        order.is_deleted = True
        order.save(update_fields=["is_deleted"])
        logger.info(f"Order {order.id} soft-deleted by {request.user.email}.")
        return Response(
            {"message": "Order soft-deleted successfully."},
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["POST"])
    def recover(self, request, pk=None):
        order = Order.objects.filter(id=pk, is_deleted=True, user=request.user).first()
        if not order:
            return Response(
                {"error": "Order not found or not recoverable."},
                status=status.HTTP_404_NOT_FOUND,
            )
        order.is_deleted = False
        order.save(update_fields=["is_deleted"])
        logger.info(f"Order {order.id} recovered by {request.user.email}.")
        return Response(
            {
                "message": "Order recovered successfully.",
                "data": OrderSerializer(order).data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["DELETE"])
    def hard_delete(self, request, pk=None):
        order = self.get_object()
        order.delete()
        logger.warning(f"Order {order.id} permanently deleted by {request.user.email}.")
        return Response(
            {"message": "Order permanently deleted."},
            status=status.HTTP_200_OK,
        )
