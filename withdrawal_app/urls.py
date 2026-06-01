from django.urls import path
from .views import (
    EarningsSummaryView,
    WithdrawalRequestListCreateView,
    MerchantTransactionListView,
    DeliveryTransactionListView,
)

urlpatterns = [
    path('earnings/', EarningsSummaryView.as_view(), name='earnings-summary'),
    path('requests/', WithdrawalRequestListCreateView.as_view(), name='withdrawal-requests'),
    path('transactions/', MerchantTransactionListView.as_view(), name='merchant-transactions'),
    path('delivery-transactions/', DeliveryTransactionListView.as_view(), name='delivery-transactions'),
]

