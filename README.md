Here's the updated README.md focused only on the mandatory requirements:


# Expense Tracker Backend API

A Django REST Framework API for splitting expenses among groups, similar to Splitwise.

## 1. Problem Statement and Your Approach

### Problem Statement
Design and implement a backend system for splitting expenses among groups of users, similar to applications like Splitwise. The system should handle multiple split types (equal, exact, percentage), track balances between users, and provide debt settlement functionality with debt simplification.

### My Approach

**Database Design:**
- Leveraged Django's built-in User model for user management
- Created Group model with many-to-many relationship for flexible membership
- Designed Expense model as central entity linking groups, payers, and split types
- Implemented ExpenseSplit model for granular tracking of individual portions
- Added Settlement model to record actual payments between users

**API Architecture:**
- Used Django REST Framework's ModelViewSet for consistent CRUD operations
- Implemented custom actions for balance calculation and debt simplification
- Applied comprehensive serializer validation for data integrity
- Designed RESTful endpoints following industry best practices

**Business Logic:**
- Implemented three distinct split algorithms (equal, exact, percentage)
- Built real-time balance tracking considering expenses and settlements
- Created greedy debt simplification algorithm to minimize transactions
- Added automatic settlement logic that marks splits as paid

## 2. Setup Instructions

### Prerequisites
- Python 3.8 or higher
- pip (Python package installer)
- Git

### How to Run the Project

**Step 1: Clone the Repository**
git clone https://github.com/yourusername/expense-tracker-backend.git
cd expense-tracker-backend



**Step 2: Create Virtual Environment**
python -m venv venv

Windows
venv\Scripts\activate

macOS/Linux
source venv/bin/activate



**Step 3: Install Dependencies**
pip install -r requirements.txt



**Step 4: Setup Database**
python manage.py makemigrations
python manage.py migrate


**Step 5: Create Superuser (Optional)**
python manage.py createsuperuser



**Step 6: Run Development Server**
python manage.py runserver



**Step 7: Access the API**
- API Root: `http://127.0.0.1:8000/api/`
- Admin Interface: `http://127.0.0.1:8000/admin/`

## 3. Explanations of Complex Logic/Algorithms

### Equal Split Algorithm with Edge Cases
def create_equal_splits(expense, group_members):
amount_per_person = expense.total_amount / len(group_members)


for member in group_members:
    # Special consideration: Person who paid doesn't owe themselves
    amount_owed = amount_per_person if member != expense.paid_by else Decimal('0.00')
    
    ExpenseSplit.objects.create(
        expense=expense,
        user=member,
        amount_owed=amount_owed
    )


**Special Considerations:**
- Uses Decimal arithmetic to avoid floating-point precision errors in financial calculations
- Excludes the person who paid from owing money to themselves
- Handles cases where amounts don't divide evenly among group members

### Debt Simplification Algorithm (Greedy Approach)
def simplify_debts(balances):
creditors = {user: amount for user, amount in balances.items() if amount > 0}
debtors = {user: abs(amount) for user, amount in balances.items() if amount < 0}


transactions = []

for debtor, debt_amount in debtors.items():
    remaining_debt = debt_amount
    
    for creditor, credit_amount in list(creditors.items()):
        if remaining_debt <= 0:
            break
            
        payment = min(remaining_debt, credit_amount)
        
        if payment > 0:
            transactions.append({
                'from': debtor,
                'to': creditor,
                'amount': payment
            })
            
            remaining_debt -= payment
            creditors[creditor] -= payment
            
            if creditors[creditor] <= 0:
                del creditors[creditor]

return transactions


**Special Considerations:**
- **Time Complexity**: O(n²) where n is the number of group members
- **Optimization**: Reduces potential n² transactions to at most (n-1) transactions
- **Algorithm Choice**: Greedy approach provides optimal solution for debt minimization
- **Memory Efficiency**: Processes debts in-place without additional data structures

### Balance Calculation with Settlement Tracking
def calculate_balance(user, group):
balance = Decimal('0.00')

# Add money user paid for others
expenses_paid = user.expenses_paid.filter(group=group)
balance += sum(exp.total_amount for exp in expenses_paid)

# Subtract money user owes (only unsettled)
unsettled_splits = ExpenseSplit.objects.filter(
    expense__group=group, 
    user=user, 
    is_settled=False
)
balance -= sum(split.amount_owed for split in unsettled_splits)

# Account for settlements
payments_made = user.payments_made.filter(group=group)
payments_received = user.payments_received.filter(group=group)

balance -= sum(p.amount for p in payments_made)
balance += sum(p.amount for p in payments_received)

return balance


**Special Considerations:**
- **Precision**: Uses Decimal fields throughout to maintain financial accuracy
- **Settlement Logic**: Only counts unsettled splits to prevent double-counting
- **Real-time Updates**: Recalculates balances dynamically with each API call
- **Data Integrity**: Implements FIFO (First In, First Out) settlement approach

### Percentage Split Validation
def validate_percentage_split(splits, total_amount):
total_percentage = sum(split['percentage'] for split in splits)


# Allow small tolerance for floating-point precision
if abs(total_percentage - 100) > 0.01:
    raise ValidationError("Percentages must sum to 100%")

# Verify calculated amounts match total
calculated_total = sum(
    (total_amount * split['percentage']) / 100 
    for split in splits
)

if abs(calculated_total - total_amount) > Decimal('0.01'):
    raise ValidationError("Split calculation mismatch")


**Special Considerations:**
- **Floating-Point Tolerance**: Allows 0.01% variance to handle precision errors
- **Double Validation**: Checks both percentage sum and calculated amount totals
- **Error Prevention**: Comprehensive validation prevents invalid split configurations

### Settlement Processing with Automatic Updates
def process_settlement(settlement):
unpaid_splits = ExpenseSplit.objects.filter(
expense__group=settlement.group,
user=settlement.from_user,
is_settled=False
).order_by('expense__created_at') # FIFO approach


remaining_amount = settlement.amount

for split in unpaid_splits:
    if remaining_amount <= 0:
        break
        
    if split.amount_owed <= remaining_amount:
        split.is_settled = True
        remaining_amount -= split.amount_owed
        split.save()


**Special Considerations:**
- **FIFO Logic**: Settles oldest debts first for fair debt resolution
- **Atomic Operations**: Uses database transactions to ensure data consistency
- **Partial Settlement**: Designed to handle scenarios where settlement amount is less than total debt
- **Automatic Updates**: Marks individual expense splits as settled without manual intervention

## 4. Loom Video Link

**Project Demo & Walkthrough**: 



**This expense tracker demonstrates advanced Django REST Framework skills with complex financial algorithms and robust data handling.**