from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import GroupViewSet, UserViewSet, ExpenseViewSet,SettlementViewSet
router = DefaultRouter()
router.register(r'groups', GroupViewSet)
router.register(r'users', UserViewSet)
router.register(r'expenses', ExpenseViewSet)
router.register(r'settlements', SettlementViewSet)


urlpatterns = [
    path('api/', include(router.urls)),
]
