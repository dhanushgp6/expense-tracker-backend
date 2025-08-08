from rest_framework import serializers
from decimal import Decimal
from django.contrib.auth.models import User
from .models import Group, Expense, ExpenseSplit, Settlement

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email']

class GroupSerializer(serializers.ModelSerializer):
    members = UserSerializer(many=True, read_only=True)
    member_ids = serializers.ListField(
        child=serializers.IntegerField(), 
        write_only=True, 
        required=False,
        allow_empty=True
    )
    
    class Meta:
        model = Group
        fields = ['id', 'name', 'description', 'created_by', 'members', 'member_ids', 'created_at']
        read_only_fields = ['created_by', 'created_at']
    
    def create(self, validated_data):
        # Remove member_ids from validated_data before creating Group
        member_ids = validated_data.pop('member_ids', [])
        
        # Create the group without member_ids
        group = Group.objects.create(**validated_data)
        
        # Add members if provided
        if member_ids:
            members = User.objects.filter(id__in=member_ids)
            group.members.set(members)
        
        return group


class ExpenseSplitSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    
    class Meta:
        model = ExpenseSplit
        fields = ['id', 'user', 'amount_owed', 'percentage', 'is_settled']

class ExpenseDetailSerializer(serializers.ModelSerializer):
    splits = ExpenseSplitSerializer(many=True, read_only=True)
    paid_by = UserSerializer(read_only=True)
    
    class Meta:
        model = Expense
        fields = ['id', 'group', 'description', 'total_amount', 'paid_by', 'split_type', 'splits', 'created_at']

class ExpenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Expense
        fields = ['id', 'group', 'description', 'total_amount', 'paid_by', 'split_type', 'created_at']
        read_only_fields = ['created_at']
    
    def validate_total_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than 0")
        if value > Decimal('999999.99'):
            raise serializers.ValidationError("Amount too large")
        return value
    
    def validate(self, data):
        # Check if paid_by user is member of the group
        if data.get('paid_by') and data.get('group'):
            if data['paid_by'] not in data['group'].members.all():
                raise serializers.ValidationError("Person who paid must be a member of the group")
        
        # Validate split data for percentage and exact splits
        request = self.context.get('request')
        if request and data.get('split_type'):
            split_data = request.data.get('splits', [])
            
            if data['split_type'] == 'percentage':
                if not split_data:
                    raise serializers.ValidationError("Percentage split requires split details")
                
                total_percentage = sum([float(split.get('percentage', 0)) for split in split_data])
                if abs(total_percentage - 100) > 0.01:
                    raise serializers.ValidationError("Percentages must add up to 100%")
            
            elif data['split_type'] == 'exact':
                if not split_data:
                    raise serializers.ValidationError("Exact split requires split details")
                
                total_split_amount = sum([Decimal(str(split.get('amount', 0))) for split in split_data])
                if abs(total_split_amount - data['total_amount']) > Decimal('0.01'):
                    raise serializers.ValidationError("Split amounts must equal total expense amount")
        
        return data

class SettlementSerializer(serializers.ModelSerializer):
    from_user = UserSerializer(read_only=True)
    to_user = UserSerializer(read_only=True)
    from_user_id = serializers.IntegerField(write_only=True)
    to_user_id = serializers.IntegerField(write_only=True)
    
    class Meta:
        model = Settlement
        fields = ['id', 'from_user', 'to_user', 'from_user_id', 'to_user_id', 'amount', 'group', 'created_at']
        read_only_fields = ['created_at']
    
    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Settlement amount must be greater than 0")
        return value
    
    def validate(self, data):
        from_user_id = data.get('from_user_id')
        to_user_id = data.get('to_user_id')
        
        if from_user_id == to_user_id:
            raise serializers.ValidationError("Cannot settle debt with yourself")
        
        # Check if both users are members of the group
        group = data.get('group')
        if group:
            from_user = User.objects.get(id=from_user_id)
            to_user = User.objects.get(id=to_user_id)
            
            if from_user not in group.members.all():
                raise serializers.ValidationError("Payer must be a member of the group")
            if to_user not in group.members.all():
                raise serializers.ValidationError("Receiver must be a member of the group")
        
        return data
