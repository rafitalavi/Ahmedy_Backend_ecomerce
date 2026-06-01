from .views import AcceptDeliveryTaskView, AvailableJobsView ,CompletedDeliveryListView, DeliveryJobDetailView , CourierActiveWorkView, VerifyDeliveryOTPView ,MerchantActiveCouriersAPIView
from django.urls import path    
urlpatterns = [
    path('available-jobs/', AvailableJobsView.as_view(), name='available-jobs'),
    path('deliveries/', CompletedDeliveryListView.as_view(), name='completed-deliveries'),
    path('deliveries/<str:task_id>/accept/', AcceptDeliveryTaskView.as_view(), name='accept-task'),
    path('deliveries/<str:task_id>/', DeliveryJobDetailView.as_view(), name='delivery-job-detail'),
    path('courier/active-work/', CourierActiveWorkView.as_view(), name='courier-active-work'),
    path('deliveries/<str:task_id>/verify-otp/', VerifyDeliveryOTPView.as_view(), name='verify-otp'),
    path('merchant/active-couriers/', MerchantActiveCouriersAPIView.as_view(), name='merchant-active-couriers'),

]