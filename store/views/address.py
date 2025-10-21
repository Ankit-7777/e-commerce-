from rest_framework import viewsets, status, filters, serializers
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, AllowAny, IsAdminUser
from rest_framework_simplejwt.authentication import JWTAuthentication
from django.db.models import Q
from store.models import Address
from store.serializers import AddressSerializer
from store.utils.pagination import MyPageNumberPagination
import logging

logger = logging.getLogger(__name__)


class AddressViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing user addresses.
    Supports filtering, searching, soft delete, recovery, and hard delete.
    """
    serializer_class = AddressSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter]
    search_fields = ['city', 'state', 'country', 'pincode', 'address_line', 'address_type']
    pagination_class = MyPageNumberPagination

    # ----------------------------
    # Permission logic by action
    # ----------------------------
    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            # Anyone logged in can view
            permission_classes = [IsAuthenticated]
        elif self.action in ['create', 'update', 'partial_update', 'destroy', 'recover', 'delete_multiple']:
            # Only authenticated users can modify their own address
            permission_classes = [IsAuthenticated]
        elif self.action in ['hard_delete']:
            # Only admins can hard delete
            permission_classes = [IsAdminUser]
        else:
            # Public or safe methods
            permission_classes = [AllowAny]
        return [permission() for permission in permission_classes]

    def get_queryset(self):
        user = self.request.user
        queryset = Address.objects.filter(user=user)
        search_query = self.request.query_params.get('q')

        if search_query:
            queryset = queryset.filter(
                Q(city__icontains=search_query) |
                Q(state__icontains=search_query) |
                Q(country__icontains=search_query) |
                Q(address_line__icontains=search_query) |
                Q(pincode__icontains=search_query) |
                Q(address_type__icontains=search_query)
            )

        include_deleted = self.request.query_params.get('include_deleted')
        if include_deleted != 'true':
            queryset = queryset.filter(is_deleted=False)

        filters_params = {
            'is_default': self.request.query_params.get('is_default'),
            'address_type': self.request.query_params.get('address_type'),
            'city': self.request.query_params.get('city'),
            'state': self.request.query_params.get('state'),
            'country': self.request.query_params.get('country'),
            'pincode': self.request.query_params.get('pincode')
        }
        for key, value in filters_params.items():
            if value is not None:
                queryset = queryset.filter(**{f"{key}__iexact": value})

        return queryset.order_by('-is_default', '-created_at')

    # ----------------------------
    # CRUD Operations
    # ----------------------------
    def list(self, request, *args, **kwargs):
        try:
            queryset = self.get_queryset()
            page = self.paginate_queryset(queryset)
            serializer = self.get_serializer(page if page else queryset, many=True)
            return self.get_paginated_response(serializer.data) if page else Response({
                "message": "Addresses retrieved successfully",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to retrieve addresses: {str(e)}")
            return Response({"error": "Failed to retrieve addresses."},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            return Response({"message": "Address retrieved successfully", "data": serializer.data},
                            status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to retrieve address: {str(e)}")
            return Response({"error": "Failed to retrieve address."},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data, context={'request': request})
            serializer.is_valid(raise_exception=True)
            self.perform_create(serializer)
            return Response({"message": "Address created successfully", "data": serializer.data},
                            status=status.HTTP_201_CREATED)
        except serializers.ValidationError as ve:
            # return clean validation messages (missing or invalid fields)
            return Response({"error": ve.detail}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Failed to create address: {str(e)}")
            return Response({"error": "Address creation failed."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def update(self, request, *args, **kwargs):
        try:
            partial = kwargs.pop('partial', False)
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=partial, context={'request': request})
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            msg = "Address updated successfully" if not partial else "Address partially updated successfully"
            return Response({"message": msg, "data": serializer.data}, status=status.HTTP_200_OK)
        except serializers.ValidationError as ve:
            return Response({"error": ve.detail}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            logger.error(f"Failed to update address: {str(e)}")
            return Response({"error": "Address update failed."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            instance.is_deleted = True
            instance.save()
            return Response({"message": "Address soft deleted successfully"}, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"Failed to delete address: {str(e)}")
            return Response({"error": "Address deletion failed."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ----------------------------
    # Custom Actions
    # ----------------------------
    @action(detail=True, methods=['POST'])
    def recover(self, request, pk=None):
        try:
            address = Address.objects.get(pk=pk, user=request.user, is_deleted=True)
            address.is_deleted = False
            address.save()
            return Response({"message": "Address recovered successfully"}, status=status.HTTP_200_OK)
        except Address.DoesNotExist:
            return Response({"error": "Address not found or not deleted"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=True, methods=['DELETE'])
    def hard_delete(self, request, pk=None):
        try:
            address = Address.objects.get(pk=pk, user=request.user)
            address.delete()
            return Response({"message": "Address permanently deleted"}, status=status.HTTP_204_NO_CONTENT)
        except Address.DoesNotExist:
            return Response({"error": "Address not found"}, status=status.HTTP_404_NOT_FOUND)

    @action(detail=False, methods=['GET'])
    def search(self, request):
        query = request.GET.get('query', '').strip()
        if not query:
            return Response({"error": "Query parameter is required"},
                            status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        queryset = Address.objects.filter(user=request.user).filter(
            Q(city__icontains=query) |
            Q(state__icontains=query) |
            Q(country__icontains=query) |
            Q(address_line__icontains=query) |
            Q(pincode__icontains=query) |
            Q(address_type__icontains=query)
        )
        if not queryset.exists():
            return Response({"message": "No addresses found for the given query."},
                            status=status.HTTP_404_NOT_FOUND)

        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page if page else queryset, many=True)
        return self.get_paginated_response(serializer.data) if page else Response(
            {"message": f"Found {queryset.count()} addresses matching the search criteria",
             "data": serializer.data}, status=status.HTTP_200_OK
        )

    @action(detail=False, methods=['DELETE'])
    def delete_multiple(self, request):
        ids = request.data.get('ids', [])
        if not ids:
            return Response({"error": "No IDs provided"}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        addresses = Address.objects.filter(user=request.user, id__in=ids)
        if not addresses.exists():
            return Response({"message": "No addresses found for the provided IDs."},
                            status=status.HTTP_404_NOT_FOUND)

        count = addresses.update(is_deleted=True)
        return Response({"message": f"{count} addresses soft deleted successfully"},
                        status=status.HTTP_200_OK)
