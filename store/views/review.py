from rest_framework import viewsets, status
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework.decorators import action
from django.shortcuts import get_object_or_404
from store.models import Review, Product
from store.serializers import ReviewSerializer
from store.utils.pagination import MyPageNumberPagination


class ReviewViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing product reviews.
    Supports: list, create, retrieve, update, partial_update, destroy
    """
    serializer_class = ReviewSerializer
    permission_classes = [AllowAny]  # Anyone can read reviews
    pagination_class = MyPageNumberPagination

    def get_queryset(self):
        """
        If 'product_id' is in kwargs, filter reviews for that product.
        Otherwise, return all reviews.
        """
        product_id = self.kwargs.get("product_id")
        queryset = Review.objects.select_related('user', 'product').all()
        if product_id:
            queryset = queryset.filter(product_id=product_id)
        return queryset

    def get_permissions(self):
        """
        Only authenticated users can create, update, or delete reviews.
        """
        if self.action in ['create', 'update', 'partial_update', 'destroy']:
            self.permission_classes = [IsAuthenticated]
        else:
            self.permission_classes = [AllowAny]
        return super().get_permissions()

    def perform_create(self, serializer):
        """
        Automatically assign the logged-in user to the review.
        """
        product_id = self.kwargs.get("product_id")
        product = get_object_or_404(Product, id=product_id, is_active=True)
        serializer.save(user=self.request.user, product=product)

    def perform_update(self, serializer):
        """
        Ensure updated review still respects validation rules.
        """
        serializer.save()

    @action(detail=False, methods=['GET'])
    def my_reviews(self, request):
        """
        Optional endpoint to get reviews by the current authenticated user.
        """
        user = request.user
        if not user.is_authenticated:
            return Response({"error": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        queryset = Review.objects.filter(user=user).select_related('product')
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page else Response({"data": serializer.data}, status=status.HTTP_200_OK)
