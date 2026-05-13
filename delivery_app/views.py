from django.shortcuts import get_object_or_404, render
from rest_framework.views import APIView

from orders.models import ResturantOrder ,EcommerceOrder
from .models import DeliveryTask
from .serializers import CurrentWorkSerializer, DeliveryTaskDetailSerializer, DeliveryTaskSerializer ,DeliveryTaskHistorySerializer, DeliveryVerifySerializer
from .utlis import BaseAPIView ,StandardResultsSetPagination
from user_locations.models import DeliveryLiveLocation
from rest_framework import permissions
from django.db.models import Q
# Create your views here.
from math import radians, cos, sin, asin, sqrt
from rest_framework import status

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
        # 1. Get the task and ensure it's still available for pickup
        task = get_object_or_404(DeliveryTask, task_id=task_id)

        if task.status != DeliveryTask.TaskStatus.AVAILABLE:
            return self.send_response(
                success=False, 
                message="This task has already been taken by another courier.", 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. Assign the courier and update Task status
        task.courier = request.user
        task.status = DeliveryTask.TaskStatus.ACCEPTED
        task.save() 

        # 3. Synchronize the Linked Order Status
        order = task.order
        
        # Check if it is an Ecommerce Order
        # delivery_app/views.py

        if isinstance(order, EcommerceOrder):
            order.status = 'ASSIGNED'
            order.save()
        elif isinstance(order, ResturantOrder):
            order.status = 'ASSIGNED'
            order.save()

        # 4. Return updated task data using your refactored serializer
        serializer = DeliveryTaskSerializer(task)
        return self.send_response(
            success=True,
            message=f"Task accepted. Order {order.order_id} is now ASSIGNED.",
            data=serializer.data
        )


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

        if task.status != DeliveryTask.TaskStatus.PICKED_UP:
            return self.send_response(
                success=False, 
                message="Only orders that are 'Picked Up' can be verified.", 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = DeliveryVerifySerializer(
            data=request.data, 
            context={'task': task, 'request': request}
        )

        if serializer.is_valid():
            serializer.save()
            return self.send_response(
                success=True, 
                message="Delivery completed successfully!",
                data={"status": "DELIVERED"}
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
        # 1. Filter Queryset for both Delivered and Cancelled statuses
        queryset = DeliveryTask.objects.filter(
            status__in=[
                DeliveryTask.TaskStatus.DELIVERED, 
                DeliveryTask.TaskStatus.CANCELLED
            ]
        ).order_by('-delivered_at', '-created_at')

        # 2. Extract params (FIXED: query_params instead of query_param)
        search_query = request.query_params.get('search')
        status_filter = request.query_params.get('status')

        # 3. Apply optional filtering
        if search_query:
            queryset = queryset.filter(task_id__icontains=search_query)
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        # 4. Handle Pagination
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            # We serialize the specific page, not the whole queryset
            serializer = DeliveryTaskHistorySerializer(page, many=True)
            
            # Formulating the paginated response data
            paginated_data = {
                "count": paginator.page.paginator.count,
                "total_pages": paginator.page.paginator.num_pages,
                "current_page": paginator.page.number,
                "next": paginator.get_next_link(),
                "previous": paginator.get_previous_link(),
                "tasks": serializer.data
            }
            return self.send_response(
                success=True, 
                message="Completed tasks retrieved.", 
                data=paginated_data
            )

        # Fallback for empty results or if pagination fails
        serializer = DeliveryTaskHistorySerializer(queryset, many=True)
        return self.send_response(success=True, data=serializer.data)