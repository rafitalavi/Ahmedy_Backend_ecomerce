from django.urls import path
from .views import (
    EarningsSummaryView,
    WithdrawalRequestListCreateView,
    MerchantTransactionListView,
)

urlpatterns = [
    path('earnings/', EarningsSummaryView.as_view(), name='earnings-summary'),
    path('requests/', WithdrawalRequestListCreateView.as_view(), name='withdrawal-requests'),
    path('transactions/', MerchantTransactionListView.as_view(), name='merchant-transactions'),
]
