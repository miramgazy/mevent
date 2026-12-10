from django.contrib import admin
from .models import User, Cafe, CafeHall, BanquetBooking, BookingItem, PrepaymentHistory


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'email', 'role', 'cafe', 'is_staff')
    list_filter = ('role', 'cafe')


@admin.register(Cafe)
class CafeAdmin(admin.ModelAdmin):
    list_display = ('name', 'address', 'status', 'public_calendar')
    list_filter = ('status', 'public_calendar')
    search_fields = ('name', 'address')


@admin.register(CafeHall)
class CafeHallAdmin(admin.ModelAdmin):
    list_display = ('name', 'cafe', 'capacity', 'color', 'is_active', 'iiko_table_label')
    list_filter = ('cafe', 'is_active')
    search_fields = ('name', 'iiko_table_id', 'iiko_table_label')


class BookingItemInline(admin.TabularInline):
    model = BookingItem
    extra = 0


@admin.register(BanquetBooking)
class BanquetBookingAdmin(admin.ModelAdmin):
    list_display = ('client_name', 'cafe', 'source', 'date', 'time', 'event_status', 'total_price', 'prepayment')
    list_filter = ('cafe', 'source', 'event_status', 'date')
    search_fields = ('client_name', 'client_phone', 'external_id')
    inlines = [BookingItemInline]


@admin.register(PrepaymentHistory)
class PrepaymentHistoryAdmin(admin.ModelAdmin):
    list_display = ('booking', 'amount', 'payment_type', 'assistant', 'created_at')
    list_filter = ('payment_type', 'created_at')
