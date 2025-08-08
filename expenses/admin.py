from django.contrib import admin
from .models import Group, Expense, ExpenseSplit, Settlement

@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ['name', 'created_by', 'created_at']
    filter_horizontal = ['members']

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ['description', 'total_amount', 'paid_by', 'split_type', 'group', 'created_at']
    list_filter = ['split_type', 'group']

@admin.register(ExpenseSplit)
class ExpenseSplitAdmin(admin.ModelAdmin):
    list_display = ['expense', 'user', 'amount_owed', 'is_settled']
    list_filter = ['is_settled']

@admin.register(Settlement)
class SettlementAdmin(admin.ModelAdmin):
    list_display = ['from_user', 'to_user', 'amount', 'group', 'created_at']
