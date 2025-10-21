import logging
from django.db import transaction
from django.db.models import Q
from rest_framework import viewsets, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny

from store.models import Category, Product
from store.serializers import CategorySerializer, ProductSerializer
from store.utils.pagination import MyPageNumberPagination
from store.utils.cache import get_from_cache, set_to_cache, delete_cache_pattern

logger = logging.getLogger(__name__)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all().order_by('-created_at')
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]
    pagination_class = MyPageNumberPagination

    # ---------------- LIST ----------------
    # def list(self, request, *args, **kwargs):
    #     try:
    #         page_number = request.query_params.get('page', '1')
    #         cache_key = f"category_list_page_{page_number}"

    #         cached_data = get_from_cache(cache_key)
    #         if cached_data:
    #             logger.info("Categories fetched from cache.")
    #             return Response(cached_data, status=status.HTTP_200_OK)

    #         queryset = self.get_queryset()
    #         page = self.paginate_queryset(queryset)
    #         serializer = self.get_serializer(page, many=True)
    #         response = self.get_paginated_response(serializer.data)

    #         set_to_cache(cache_key, response.data)
    #         logger.info("Categories fetched from DB and cached.")
    #         return response

    #     except Exception as e:
    #         logger.error(f"Failed to retrieve categories: {str(e)}")
    #         return Response({"error": "Failed to retrieve categories."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
    def list(self, request, *args, **kwargs):
        try:
            page_number = request.query_params.get('page', '1')
            cache_key = f"category_list_page_{page_number}"

            # Try fetching from cache
            cached_data = get_from_cache(cache_key)
            if cached_data:
                logger.info(f"Categories page {page_number} fetched from cache.")
                return Response(cached_data, status=status.HTTP_200_OK)

            # Fetch from DB with pagination
            queryset = self.get_queryset()
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page, many=True)
            response = self.get_paginated_response(serializer.data)

            # Cache the paginated response
            set_to_cache(cache_key, response.data)

            return response

        except Exception as e:
            logger.error(f"Failed to retrieve categories: {str(e)}")
            return Response({"error": "Failed to retrieve categories."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


        # ---------------- RETRIEVE ----------------
        def retrieve(self, request, *args, **kwargs):
            try:
                category = self.get_object()
                serializer = self.get_serializer(category)
                return Response({
                    "message": "Category retrieved successfully.",
                    "data": serializer.data
                }, status=status.HTTP_200_OK)
            except Exception as e:
                logger.error(f"Retrieve error: {str(e)}")
                return Response({"error": "Category not found."}, status=status.HTTP_404_NOT_FOUND)

    # ---------------- CREATE ----------------
    @transaction.atomic
    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            category = serializer.save()
            delete_cache_pattern("category_list_")  # Clear all cached category pages
            logger.info(f"Category '{category.name}' created successfully.")
            return Response({
                "message": "Category created successfully.",
                "data": serializer.data
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.error(f"Create error: {str(e)}")
            return Response({"error": "Failed to create category."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ---------------- UPDATE ----------------
    @transaction.atomic
    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop('partial', False)
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=partial)
            serializer.is_valid(raise_exception=True)
            category = serializer.save()
            delete_cache_pattern("category_list_")
            logger.info(f"Category '{category.name}' updated successfully.")
            return Response({
                "message": "Category updated successfully.",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Update error: {str(e)}")
            return Response({"error": "Failed to update category."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ---------------- DESTROY ----------------
    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            name = instance.name
            instance.delete()
            delete_cache_pattern("category_list_")
            logger.info(f"Category '{name}' deleted successfully.")
            return Response({"message": f"Category '{name}' deleted successfully."}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Delete error: {str(e)}")
            return Response({"error": "Failed to delete category."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ---------------- SEARCH ----------------
    @action(detail=False, methods=['GET'])
    def search(self, request):
        """
        Search categories by name or description.
        Example: /api/categories/search/?query=electronics
        """
        try:
            query = request.GET.get('query', '').strip()
            if not query:
                return Response({"error": "Please provide a search query."}, status=status.HTTP_400_BAD_REQUEST)

            queryset = Category.objects.filter(
                Q(name__icontains=query) |
                Q(description__icontains=query)
            ).order_by('-created_at')

            if not queryset.exists():
                return Response({"message": "No categories found matching your query."}, status=status.HTTP_404_NOT_FOUND)

            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        except Exception as e:
            logger.error(f"Search error: {str(e)}")
            return Response({"error": "Failed to search categories."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ---------------- PRODUCTS UNDER CATEGORY ----------------
    @action(detail=True, methods=['GET'])
    def products(self, request, pk=None):
        """
        Get all products under a specific category.
        Example: /api/categories/{id}/products/
        """
        try:
            category = self.get_object()
            products = Product.objects.filter(category=category).order_by('-created_at')

            if not products.exists():
                return Response({"message": "No products found in this category."}, status=status.HTTP_404_NOT_FOUND)

            page = self.paginate_queryset(products)
            serializer = ProductSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        except Exception as e:
            logger.error(f"Products fetch error: {str(e)}")
            return Response({"error": "Failed to fetch products for this category."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
