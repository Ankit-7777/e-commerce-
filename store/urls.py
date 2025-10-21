from django.conf import settings
from django.conf.urls.static import static
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_nested import routers

from store.views import (
    AddressViewSet,
    CategoryViewSet,
    ProductViewSet,
    CartViewSet,
    OrderViewSet,
    ReviewViewSet,
    RedisMonitorView,
    EmailAuthAPI,
    UserUpdateView,
    UserChangePasswordView,
    SendPasswordResetEmailView,
    UserPasswordResetView
)

router = DefaultRouter()
router.register(r'addresses', AddressViewSet, basename='address') 
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'products', ProductViewSet, basename='product')
router.register(r'carts', CartViewSet, basename='cart')
router.register(r'orders', OrderViewSet, basename='order')

products_router = routers.NestedDefaultRouter(router, r'products', lookup='product')
products_router.register(r'reviews', ReviewViewSet, basename='product-reviews')

urlpatterns = [
    path('', include(router.urls)),
    path('', include(products_router.urls)),
    path("email/", EmailAuthAPI.as_view(), name="email_auth"),
    path("update/", UserUpdateView.as_view(), name="user_update"),
    path("change-password/", UserChangePasswordView.as_view(), name="user_change_password"),
    path("send-reset-email/", SendPasswordResetEmailView.as_view(), name="send_reset_email"),
    path("reset-password/<uid>/<token>/", UserPasswordResetView.as_view(), name="user_password_reset"),
    path("redis-monitor/", RedisMonitorView.as_view(), name="redis_monitor"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

