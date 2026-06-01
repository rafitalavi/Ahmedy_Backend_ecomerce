from django.shortcuts import get_object_or_404, render
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction
from django.contrib.contenttypes.models import ContentType
from orders.models import ResturantOrder ,EcommerceOrder
from .models import DeliveryTask, TaskActivityLog
from .serializers import CurrentWorkSerializer, DeliveryTaskDetailSerializer,ActiveCourierSerializer, DeliveryTaskSerializer ,DeliveryTaskHistorySerializer, DeliveryVerifySerializer
from .utlis import BaseAPIView ,StandardResultsSetPagination
from user_locations.models import DeliveryLiveLocation
from rest_framework import permissions
from django.db.models import Q
from math import radians, cos, sin, asin, sqrt
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .emails import send_pickup_emails, send_delivery_emails
def calculate_distance(lat1, lon1, lat2, lon2):
    # Haversine formula to find distance in KM
    R = 6371 
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * asin(sqrt(a))

class AvailableJobsView(BaseAPIView):
    def get(self, request):
        user = request.user
        # Ensure they aren't already on a task
        if DeliveryTask.objects.filter(courier=user, status__in=['ACCEPTED', 'PICKED_UP']).exists():
            return self.send_response(success=True, message="Finish your current job first.", data=[])

        # Get the delivery boy's live location from your new model
        current_loc = DeliveryLiveLocation.objects.filter(delivery_boy__user=user).first()
        if not current_loc:
            return self.send_response(success=False, message="Please enable GPS to see jobs.")

        # Get all available tasks
        all_available = DeliveryTask.objects.filter(status='AVAILABLE', courier__isnull=True)
        
        nearby_jobs = []
        for task in all_available:
                # Assume MerchantProfile has lat/lon
                if hasattr(task.order, 'merchant'):
                    merchant_loc = task.order.merchant
                    dist = calculate_distance(
                        current_loc.latitude, current_loc.longitude,
                        merchant_loc.latitude, merchant_loc.longitude
                    )
                    if dist <= 5.0: # Only show jobs within 5km
                        nearby_jobs.append(task)

        serializer = DeliveryTaskSerializer(nearby_jobs, many=True)
        return self.send_response(success=True, data=serializer.data)
class AcceptDeliveryTaskView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, task_id):
        task = get_object_or_404(DeliveryTask, task_id=task_id)

        if task.status != DeliveryTask.TaskStatus.AVAILABLE:
            return self.send_response(success=False, message="Task already taken.", status_code=400)

        with transaction.atomic():
            # 1. Update Task
            task.courier = request.user
            task.status = DeliveryTask.TaskStatus.ACCEPTED
            task.save() # This triggers the 'ACCEPTED' notification in signals.py

            # 2. Update Linked Order
            order = task.order
            if order:
                order.status = 'ASSIGNED' # Or use your Choice enum
                order.save() 

        serializer = DeliveryTaskSerializer(task)
        return self.send_response(success=True, message="Task accepted.", data=serializer.data)

class CancelDeliveryTaskView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, task_id):
       
        task = get_object_or_404(DeliveryTask, task_id=task_id, courier=request.user)

        if task.status not in [DeliveryTask.TaskStatus.ACCEPTED, DeliveryTask.TaskStatus.PICKED_UP]:
            return self.send_response(
                success=False, 
                message="Cannot cancel a task that is already delivered or available.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
           
            TaskActivityLog.objects.create(
                task=task,
                courier=request.user,
                action=TaskActivityLog.ActionType.CANCELED,
                reason=request.data.get('reason', 'Courier opted out')
            )

           
            task.status = DeliveryTask.TaskStatus.AVAILABLE
            task.courier = None  
            task.accepted_at = None 
            task.save()

           
            order = task.order
            if order:
                order.status = 'READY' 
                order.save()

        return self.send_response(success=True, message="Task returned to the available pool.")


class DeliveryJobDetailView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, task_id):
        # Fetch the task
        task = get_object_or_404(DeliveryTask, task_id=task_id)
        
        # Security: Optional - only allow the assigned courier or available tasks to be seen
        if task.courier and task.courier != request.user:
            return self.send_response(
                success=False, 
                message="You are not authorized to view this task.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        serializer = DeliveryTaskDetailSerializer(task)
        return self.send_response(
            success=True,
            message="Job details retrieved.",
            data=serializer.data
        ) 

class CourierActiveWorkView(BaseAPIView):
    """
    Returns the list of tasks the courier is currently working on.
    (Accepted or Picked Up)
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # 1. Role Check
        if request.user.role != 'DELIVERY':
            return self.send_response(
                success=False, 
                message="Only couriers can view their active work list.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        # 2. Filter for Active Tasks
        # We exclude AVAILABLE (not taken), DELIVERED (finished), and CANCELLED
        active_tasks = DeliveryTask.objects.filter(
            courier=request.user,
            status__in=[
                DeliveryTask.TaskStatus.ACCEPTED, 
                DeliveryTask.TaskStatus.PICKED_UP
            ]
        ).order_by('-created_at')

        # 3. Pagination (using your custom class)
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(active_tasks, request)

        serializer = CurrentWorkSerializer(page, many=True)
        
        return self.send_response(
            success=True,
            message="Active work list retrieved.",
            data={
                "count": active_tasks.count(),
                "tasks": serializer.data
            }
        )
  
  
  
class VerifyDeliveryOTPView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, task_id):
        # Ensure only the assigned courier can verify
        task = get_object_or_404(DeliveryTask, task_id=task_id, courier=request.user)

        if task.status not in [DeliveryTask.TaskStatus.ACCEPTED, DeliveryTask.TaskStatus.PICKED_UP]:
            return self.send_response(
                success=False, 
                message="Only orders that are 'Accepted' or 'Picked Up' can be verified.", 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = DeliveryVerifySerializer(
            data=request.data, 
            context={'task': task, 'request': request}
        )

        if serializer.is_valid():
            task = serializer.save()

            # Send email notifications to customer, merchant, and delivery person
            if task.status == DeliveryTask.TaskStatus.DELIVERED:
                msg = "Delivery completed successfully!"
                send_delivery_emails(task)
            else:
                msg = "Order picked up successfully!"
                send_pickup_emails(task)

            return self.send_response(
                success=True, 
                message=msg,
                data={"status": task.status}
            )
        
        return self.send_response(
            success=False, 
            message="Verification failed.", 
            data=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )
  
   
class CompletedDeliveryListView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user

        canceled_task_ids = TaskActivityLog.objects.filter(
            courier=user, 
            action='CANCELED'
        ).values_list('task_id', flat=True)

        queryset = DeliveryTask.objects.filter(
            Q(courier=user, status=DeliveryTask.TaskStatus.DELIVERED) |
            Q(id__in=canceled_task_ids)
        ).order_by('-delivered_at', '-created_at')

        search_query = request.query_params.get('search')
        status_filter = request.query_params.get('status')

        if search_query:
            queryset = queryset.filter(task_id__icontains=search_query)
        

        if status_filter:
            queryset = queryset.filter(status=status_filter)

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = DeliveryTaskHistorySerializer(page, many=True)
            return self.send_response(
                success=True, 
                message="History retrieved.", 
                data={
                    "count": paginator.page.paginator.count,
                    "tasks": serializer.data,
                    "next": paginator.get_next_link(),
                    "previous": paginator.get_previous_link()
                }
            )

        serializer = DeliveryTaskHistorySerializer(queryset, many=True)
        return self.send_response(success=True, data=serializer.data)






class MerchantActiveCouriersAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        
        # Ensure the logged-in user actually has a merchant profile
        if not hasattr(user, 'merchant_profile'):
            return Response({"detail": "User is not a merchant."}, status=status.HTTP_403_FORBIDDEN)
            
        merchant = user.merchant_profile

        # 1. Get the ContentTypes for this merchant's order models
        restaurant_order_type = ContentType.objects.get(app_label='orders', model='resturantorder')
        ecommerce_order_type = ContentType.objects.get(app_label='orders', model='ecommerceorder')

        # 2. Query delivery tasks currently active for this merchant's orders
        # We look for tasks where the status is ACCEPTED or PICKED_UP
        active_tasks = DeliveryTask.objects.filter(
            status__in=[DeliveryTask.TaskStatus.ACCEPTED, DeliveryTask.TaskStatus.PICKED_UP],
            courier__isnull=False
        ).select_related('courier')

        # 3. Filter tasks belonging to this specific merchant
        # We filter across both potential order types using your existing fields
        merchant_tasks = active_tasks.filter(
            # For Restaurant Orders
            (Q(content_type=restaurant_order_type) & Q(object_id__in=merchant.resturant_orders.values_list('id', flat=True))) |
            # For Ecommerce Orders
            (Q(content_type=ecommerce_order_type) & Q(object_id__in=merchant.orders.values_list('id', flat=True)))
        )

        # 4. Serialize the data
        serializer = ActiveCourierSerializer(merchant_tasks, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)