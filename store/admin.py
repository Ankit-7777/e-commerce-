from django.contrib import admin
from django.utils.html import format_html
from store.models import (
    User, Address, Category, Product, Cart, CartItem,
    Order, OrderItem, Review, Notification
)

# -----------------------------
# Inline Models
# -----------------------------

class AddressInline(admin.TabularInline):
    model = Address
    extra = 1
    fields = ('id', 'address_type', 'address_line', 'city', 'state', 'pincode', 'is_default')
    readonly_fields = ('id',)
    classes = ('collapse',)


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 1
    fields = ('id', 'product', 'quantity')
    readonly_fields = ('id',)
    autocomplete_fields = ('product',)
    classes = ('collapse',)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('id', 'product', 'quantity', 'price')
    readonly_fields = ('id',)
    autocomplete_fields = ('product',)
    classes = ('collapse',)


class ReviewInline(admin.TabularInline):
    model = Review
    extra = 0
    fields = ('id', 'product', 'rating', 'comment')
    readonly_fields = ('id',)
    autocomplete_fields = ('product',)
    classes = ('collapse',)

# -----------------------------
# User Admin
# -----------------------------
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('id', 'email', 'first_name', 'last_name', 'phone', 'gender', 'is_staff', 'is_active', 'date_joined')
    list_filter = ('is_staff', 'is_active', 'gender', 'date_joined')
    search_fields = ('email', 'first_name', 'last_name', 'phone')
    ordering = ('-date_joined',)
    inlines = [AddressInline, ReviewInline]
    readonly_fields = ('id', 'date_joined')

    fieldsets = (
        ('Basic Info', {
            'fields': ('id', 'email', 'first_name', 'last_name', 'phone', 'dob', 'gender', 'profile_picture'),
        }),
        ('Permissions', {
            'fields': ('is_staff', 'is_superuser', 'groups', 'user_permissions'),
            'classes': ('collapse',)
        }),
        ('Important Dates', {
            'fields': ('date_joined', 'last_login'),
            'classes': ('collapse',)
        }),
    )

# -----------------------------
# Category Admin
# -----------------------------
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'slug', 'created_at', 'updated_at', 'is_deleted')
    search_fields = ('name', 'slug')
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ('id', 'created_at', 'updated_at', 'is_deleted')

    fieldsets = (
        ('Category Info', {
            'fields': ('id', 'name', 'slug', 'description')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

# -----------------------------
# Product Admin
# -----------------------------
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'category', 'price', 'stock', 'created_at')
    list_filter = ('category',)
    search_fields = ('name', 'category__name')
    autocomplete_fields = ('category',)
    readonly_fields = ('id', 'created_at', 'updated_at')
    inlines = [ReviewInline]

    fieldsets = (
        ('Product Details', {
            'fields': ('id', 'category', 'name', 'slug', 'description', 'price', 'stock', 'image')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

# -----------------------------
# Cart Admin
# -----------------------------
@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'get_total_value', 'created_at')
    search_fields = ('user__email',)
    autocomplete_fields = ('user',)
    inlines = [CartItemInline]
    readonly_fields = ('id', 'created_at', 'updated_at')

# -----------------------------
# Order Admin
# -----------------------------
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'status', 'payment_status', 'total_amount', 'created_at')
    list_filter = ('status', 'payment_status')
    search_fields = ('user__email',)
    autocomplete_fields = ('user',)
    inlines = [OrderItemInline]
    readonly_fields = ('id', 'created_at', 'updated_at')

    fieldsets = (
        ('Order Info', {
            'fields': ('id', 'user', 'address', 'total_amount', 'status', 'payment_status'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

# -----------------------------
# Review Admin
# -----------------------------
@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('id', 'product', 'user', 'rating', 'created_at')
    list_filter = ('rating',)
    search_fields = ('product__name', 'user__email')
    autocomplete_fields = ('product', 'user')
    readonly_fields = ('id', 'created_at', 'updated_at')

# -----------------------------
# Notification Admin
# -----------------------------
@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'title', 'type', 'is_read', 'created_at')
    list_filter = ('type', 'is_read')
    search_fields = ('user__email', 'title', 'message')
    autocomplete_fields = ('user',)
    readonly_fields = ('id', 'created_at', 'updated_at')

# -----------------------------
# Address Admin
# -----------------------------
@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'address_type', 'city', 'state', 'pincode', 'is_default')
    list_filter = ('address_type', 'is_default', 'city', 'state')
    search_fields = ('user__email', 'city', 'state', 'pincode')
    autocomplete_fields = ('user',)
    readonly_fields = ('id', 'created_at', 'updated_at')

# -----------------------------
# CartItem Admin
# -----------------------------
@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'cart', 'product', 'quantity', 'created_at')
    search_fields = ('cart__user__email', 'product__name')
    autocomplete_fields = ('cart', 'product')
    readonly_fields = ('id', 'created_at', 'updated_at')

# -----------------------------
# OrderItem Admin
# -----------------------------
@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'product', 'quantity', 'price', 'created_at')
    search_fields = ('order__user__email', 'product__name')
    autocomplete_fields = ('order', 'product')
    readonly_fields = ('id', 'created_at', 'updated_at')
