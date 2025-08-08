from django.shortcuts import render
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.contrib.auth.models import User
from decimal import Decimal
from .models import Group, Expense, ExpenseSplit, Settlement
from .serializers import (
    GroupSerializer, 
    ExpenseSerializer, 
    UserSerializer, 
    ExpenseDetailSerializer,
    SettlementSerializer
)

class GroupViewSet(viewsets.ModelViewSet):
    queryset = Group.objects.all()
    serializer_class = GroupSerializer
    
    def perform_create(self, serializer):
        # Automatically set the creator
        serializer.save(created_by=User.objects.first())
        member_ids = self.request.data.get('member_ids', [])
        group = serializer.save(created_by=User.objects.first())  
        
        # Add members to the group
        
        if member_ids:
            try:
                members = User.objects.filter(id__in=member_ids)
                group.members.set(members)
                group.save()
            except Exception as e:
                # Group is created but members failed - still return success
                print(f"Warning: Could not add members: {e}")
    
    @action(detail=True, methods=['post'])
    def add_member(self, request, pk=None):
        group = self.get_object()
        user_id = request.data.get('user_id')
        
        try:
            user = User.objects.get(id=user_id)
            group.members.add(user)
            return Response({'message': f'{user.username} added to group'})
        except User.DoesNotExist:
            return Response({'error': 'User not found'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=True, methods=['get'])
    def balances(self, request, pk=None):
        group = self.get_object()
        balances = {}

        # Initialize balances for all members
        for member in group.members.all():
            balances[member.username] = Decimal('0.00')
    
        # Calculate what each person owes from expenses
        expenses = Expense.objects.filter(group=group)
        for expense in expenses:
            splits = ExpenseSplit.objects.filter(expense=expense)
            for split in splits:
                if not split.is_settled:
                    balances[split.user.username] -= split.amount_owed
        
            # Person who paid gets credited
            balances[expense.paid_by.username] += expense.total_amount
    
        # Subtract settlements
        settlements = Settlement.objects.filter(group=group)
        for settlement in settlements:
            balances[settlement.from_user.username] -= settlement.amount
            balances[settlement.to_user.username] += settlement.amount
    
        return Response(balances)

    @action(detail=True, methods=['get'])
    def simplified_debts(self, request, pk=None):
        group = self.get_object()
        balances = self.get_balances_dict(group)
    
        # Separate creditors (positive balance) and debtors (negative balance)
        creditors = {user: amount for user, amount in balances.items() if amount > 0}
        debtors = {user: abs(amount) for user, amount in balances.items() if amount < 0}

        simplified_transactions = []

        # Create simplified debt transactions
        for debtor, debt_amount in debtors.items():
            remaining_debt = debt_amount
            for creditor, credit_amount in list(creditors.items()):
                if remaining_debt <= 0:
                    break
            
                payment_amount = min(remaining_debt, credit_amount)
                if payment_amount > 0:
                    simplified_transactions.append({
                        'from': debtor,
                        'to': creditor,
                        'amount': float(payment_amount)
                    })
                
                    remaining_debt -= payment_amount
                    creditors[creditor] -= payment_amount
                
                    if creditors[creditor] <= 0:
                        del creditors[creditor]
    
        return Response({
            'current_balances': balances,
            'simplified_transactions': simplified_transactions,
            'total_transactions': len(simplified_transactions)
        })

    def get_balances_dict(self, group):
        balances = {}
    
        # Initialize balances for all members
        for member in group.members.all():
            balances[member.username] = Decimal('0.00')
    
        # Calculate balances from expenses
        expenses = Expense.objects.filter(group=group)
        for expense in expenses:
            splits = ExpenseSplit.objects.filter(expense=expense)
            for split in splits:
                if not split.is_settled:
                    balances[split.user.username] -= split.amount_owed
        
            balances[expense.paid_by.username] += expense.total_amount
    
        # Subtract settlements
        settlements = Settlement.objects.filter(group=group)
        for settlement in settlements:
            balances[settlement.from_user.username] -= settlement.amount
            balances[settlement.to_user.username] += settlement.amount
    
        # Convert to float for JSON serialization
        return {user: float(amount) for user, amount in balances.items()}

class UserViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer

class ExpenseViewSet(viewsets.ModelViewSet):
    queryset = Expense.objects.all()
    serializer_class = ExpenseSerializer
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ExpenseDetailSerializer
        return ExpenseSerializer
    
    def perform_create(self, serializer):
        expense = serializer.save()
        self.create_expense_splits(expense)
    
    def create_expense_splits(self, expense):
        group_members = expense.group.members.all()
        split_data = self.request.data.get('splits', [])
        
        if expense.split_type == 'equal':
            amount_per_person = expense.total_amount / len(group_members)
            for member in group_members:
                ExpenseSplit.objects.create(
                    expense=expense,
                    user=member,
                    amount_owed=amount_per_person if member != expense.paid_by else Decimal('0.00')
                )
        
        elif expense.split_type == 'exact':
            for split in split_data:
                user = User.objects.get(id=split['user_id'])
                ExpenseSplit.objects.create(
                    expense=expense,
                    user=user,
                    amount_owed=Decimal(str(split['amount']))
                )
        
        elif expense.split_type == 'percentage':
            for split in split_data:
                user = User.objects.get(id=split['user_id'])
                percentage = Decimal(str(split['percentage']))
                amount = (expense.total_amount * percentage) / 100
                ExpenseSplit.objects.create(
                    expense=expense,
                    user=user,
                    amount_owed=amount,
                    percentage=percentage
                )

class SettlementViewSet(viewsets.ModelViewSet):
    queryset = Settlement.objects.all()
    serializer_class = SettlementSerializer
    
    def perform_create(self, serializer):
        from_user_id = self.request.data.get('from_user_id')
        to_user_id = self.request.data.get('to_user_id')
        
        from_user = User.objects.get(id=from_user_id)
        to_user = User.objects.get(id=to_user_id)
        
        settlement = serializer.save(from_user=from_user, to_user=to_user)
        
        # Mark related expense splits as settled
        self.update_expense_splits(settlement)
    
    def update_expense_splits(self, settlement):
        # Find unpaid splits between these users in this group
        unpaid_splits = ExpenseSplit.objects.filter(
            expense__group=settlement.group,
            user=settlement.from_user,
            is_settled=False
        )
        
        remaining_amount = settlement.amount
        for split in unpaid_splits:
            if remaining_amount <= 0:
                break
            
            if split.amount_owed <= remaining_amount:
                split.is_settled = True
                remaining_amount -= split.amount_owed
                split.save()
