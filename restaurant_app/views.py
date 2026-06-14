from django.shortcuts import render
from .models import FoodCategory, Food, FoodExtraImage , FoodReview
from .serializers import FoodCategorySerializer, FoodSerializer, FoodExtraImageSerializer, MerchantProfileSerializer, MerchantBannerSerializer, CategorySerializer, FoodSerializer , CategoryWithFoodSerializer , FoodReviewSerializer, CreateReviewSerializer ,ResturantOrderSerializer
# Create your views here.
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from .utils import CustomResponseMixin, IsRestaurantMerchant , BaseAPIView, calculate_distance
from rest_framework import status
from accounts.models import MerchantProfile
from orders.models import ResturantOrder, ResturantOrderItem
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework import status, permissions
from delivery_app.models import DeliveryTask
from django.db import transaction
from django.contrib.contenttypes.models import ContentType
from notifications_app.models import Notification

class CategoryListCreateView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request):
        try:
            # Safely access the profile
            merchant_profile = request.user.merchant_profile
            categories = FoodCategory.objects.filter(merchant=merchant_profile)
            serializer = FoodCategorySerializer(categories, many=True)
            return self.success_response(serializer.data, "Categories retrieved.")
            
        except MerchantProfile.DoesNotExist:
            return self.unauthorized_response("Merchant profile not found for this user.")

    def post(self, request):
        try:
            merchant_profile = request.user.merchant_profile
            serializer = FoodCategorySerializer(data=request.data)
            if serializer.is_valid():
                serializer.save(merchant=merchant_profile)
                return self.success_response(serializer.data, "Category created.", status.HTTP_201_CREATED)
            return self.error_response(serializer.errors, "Validation Error.")
            
        except MerchantProfile.DoesNotExist:
            return self.unauthorized_response("Only accounts with a Merchant Profile can create categories.")


    
class CategoryDetailView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]
    def get(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodCategorySerializer(category)
        return self.success_response(serializer.data, "Category details.")

    def patch(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        # partial=True is the key here for PATCH
        serializer = FoodCategorySerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.success_response(serializer.data, "Category partially updated.")
        return self.error_response(serializer.errors, "Patch update failed.")


    def delete(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        category.delete()
        return self.success_response(None, "Category deleted.", status.HTTP_204_NO_CONTENT)
    
    
    
    
class FoodListCreateView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request):
        # Optional category filtering: /items/?category_id=<uuid>
        cat_id = request.query_params.get('category_id')
        foods = Food.objects.filter(merchant=request.user.merchant_profile)
        if cat_id:
            foods = foods.filter(category_id=cat_id)
        
        serializer = FoodSerializer(foods, many=True)
        return self.success_response(serializer.data, "Food items retrieved.")

    def post(self, request):
        serializer = FoodSerializer(data=request.data)
        if serializer.is_valid():
            # Save the primary food object
            food = serializer.save(merchant=request.user.merchant_profile)
            
            # Handle multiple extra images from the UI 'Extras' slots
            extra_files = request.FILES.getlist('extras')
            for f in extra_files:
                FoodExtraImage.objects.create(food=food, image=f)
                
            return self.success_response(serializer.data, "Food item created.", status.HTTP_201_CREATED)
        return self.error_response(serializer.errors, "Failed to create food.")

class FoodDetailView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodSerializer(food)
        return self.success_response(serializer.data, "Food item details.")

    def patch(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodSerializer(food, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            
            # Optional: Handle extra images if sent during patch
            if 'extras' in request.FILES:
                extra_files = request.FILES.getlist('extras')
                for f in extra_files:
                    FoodExtraImage.objects.create(food=food, image=f)
            
            return self.success_response(serializer.data, "Food item partially updated.")
        return self.error_response(serializer.errors, "Patch update failed.")

    def delete(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        food.delete()
        return self.success_response(None, "Food item deleted.", status.HTTP_204_NO_CONTENT)
    
    
class CategoryToggleActiveView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def post(self, request, pk):
        """Toggle category status: Active <-> Inactive"""
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        
        category.is_active = not category.is_active
        category.save()
        
        status_text = "activated" if category.is_active else "deactivated"
        serializer = FoodCategorySerializer(category)
        
        return self.success_response(
            serializer.data, 
            f"Category successfully {status_text}."
        )
        
class FoodToggleActiveView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def post(self, request, pk):
        """Toggle food item status: Active <-> Inactive"""
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        
        food.is_active = not food.is_active
        food.save()
        
        status_text = "activated" if food.is_active else "deactivated"
        serializer = FoodSerializer(food)
        
        return self.success_response(
            serializer.data, 
            f"Food item successfully {status_text}."
        )
        
        
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import MerchantProfileSerializer# Assume you have this
from .utils import get_nearby_merchants

class NearbyRestaurantAPIView(APIView):
    def get(self, request):
        try:
            # 1. Get coordinates from query params
            lat = request.query_params.get('lat')
            lng = request.query_params.get('lng')
            
            if not lat or not lng:
                return Response(
                    {"error": "Please provide lat and lng parameters."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 2. Call the utility function
            nearby_restaurants = get_nearby_merchants(
                latitude=float(lat),
                longitude=float(lng),
                radius_km=5.0
            )

            # 3. Search filters
            shop_name = request.query_params.get('shop_name')
            city = request.query_params.get('city')

            if shop_name:
                nearby_restaurants = nearby_restaurants.filter(shop_name__icontains=shop_name)
            if city:
                nearby_restaurants = nearby_restaurants.filter(city__icontains=city)

            # 4. Serialize and return
            serializer = MerchantProfileSerializer(nearby_restaurants, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except ValueError:
            return Response(
                {"error": "Invalid coordinate format."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
from rest_framework.permissions import AllowAny

class MerchantStoreDetailAPIView(APIView):
    # This is the key! It overrides global settings for this specific view
    authentication_classes = [] 
    permission_classes = [AllowAny]

    def get(self, request, merchant_id):
        try:
            # Use select_related/prefetch_related to make it faster
            merchant = MerchantProfile.objects.select_related('user').prefetch_related('banners', 'food_categories').get(id=merchant_id)
            
            banners = merchant.banners.all()
            categories = merchant.food_categories.filter(is_active=True)

            # Average rating across all food reviews for this merchant
            from django.db.models import Avg
            avg_rating = FoodReview.objects.filter(
                food__merchant=merchant
            ).aggregate(avg=Avg('rating'))['avg']
            avg_rating = round(avg_rating, 1) if avg_rating else 0.0

            return Response({
                "merchant_info": {
                    "shop_name": merchant.shop_name,
                    "about": merchant.about,
                    "logo": merchant.logo.url if merchant.logo else None,
                    "opening_time": merchant.opening_time,
                    "closing_time": merchant.closing_time,
                    "average_rating": avg_rating,
                    "phone": merchant.user.phone_number,
                    "email": merchant.user.email,
                    "location": {
                        "latitude": float(merchant.latitude) if merchant.latitude else None,
                        "longitude": float(merchant.longitude) if merchant.longitude else None,
                        "city": merchant.city,
                        "area": merchant.area_locality,
                        "road_street": merchant.road_street,
                    },
                },
                "banners": MerchantBannerSerializer(banners, many=True).data,
                "categories": CategorySerializer(categories, many=True).data
            }, status=status.HTTP_200_OK)
            
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Merchant not found"}, status=status.HTTP_404_NOT_FOUND)
        
class FoodDetailAPIView(APIView):
    """
    Retrieves a single food item by its ID.
    Accessible without a token.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, food_id):
        # get_object_or_404 returns a clean 404 response if the ID is wrong
        food = get_object_or_404(Food.objects.prefetch_related('extra_images'), id=food_id)
        
        # Passing request in context helps the serializer build absolute image URLs
        serializer = FoodSerializer(food, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)
    
class CategoryFoodListAPIView(APIView):
    """
    Returns a single category and all food items belonging to it.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, category_id):
        # We use prefetch_related('foods') to optimize the database query
        category = get_object_or_404(
            FoodCategory.objects.prefetch_related('foods'), 
            id=category_id
        )
        
        serializer = CategoryWithFoodSerializer(category, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class FoodReviewAPIView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, food_id):
        reviews = FoodReview.objects.filter(food_id=food_id)
        serializer = FoodReviewSerializer(reviews, many=True, context={'request': request})
        return Response(serializer.data)

    def post(self, request, food_id):
        food = get_object_or_404(Food, id=food_id)
        serializer = CreateReviewSerializer(data=request.data)
        if serializer.is_valid():
            try:
                serializer.save(user=request.user, food=food)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            except Exception:
                return Response({"error": "Already reviewed."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # --- NEW: EDIT METHOD ---
    def patch(self, request, food_id):
        """
        Allows a customer to edit their existing review.
        """
        # 1. Find the review owned by the current user
        review = FoodReview.objects.filter(food_id=food_id, user=request.user).first()

        if not review:
            return Response(
                {"error": "Review not found or you are not the author."}, 
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Update the review (partial=True allows sending only 'rating' or only 'comment')
        serializer = CreateReviewSerializer(review, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, food_id):
        review = FoodReview.objects.filter(food_id=food_id, user=request.user).first()
        if not review:
            return Response({"error": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        review.delete()
        return Response({"message": "Deleted."}, status=status.HTTP_204_NO_CONTENT)
    
    
    
    
    
# Oreder Management for owener


class MerchantOrderListView(BaseAPIView):
    """
    Returns a list of PAID orders specifically for the logged-in Merchant.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        # 1. Verify User Role
        if request.user.role != 'MERCHANT':
            return self.send_response(
                success=False, 
                message="Access denied. Only merchants can view these orders.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        # 2. Filter for orders belonging to this merchant AND are paid
        orders = ResturantOrder.objects.filter(
            merchant__user=request.user,
            is_paid=True  # 👈 Added this filter
        ).order_by('-created_at')

        # 3. Serialize and Return
        serializer = ResturantOrderSerializer(orders, many=True)
        return self.send_response(
            success=True,
            message="Merchant paid orders retrieved successfully.",
            data=serializer.data
        )

class MerchantOrderDetailView(BaseAPIView):
    """
    Detailed view and status update for a single restaurant order.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, order_id):
        order = ResturantOrder.objects.filter(
            order_id=order_id, 
            merchant__user=request.user
        ).first()

        if not order:
            return self.send_response(success=False, message="Order not found.", status_code=status.HTTP_404_NOT_FOUND)

        serializer = ResturantOrderSerializer(order)
        return self.send_response(success=True, data=serializer.data)

    def patch(self, request, order_id):
        order = ResturantOrder.objects.filter(
            order_id=order_id, 
            merchant__user=request.user
        ).first()

        if not order:
            return self.send_response(success=False, message="Order not found.", status_code=status.HTTP_404_NOT_FOUND)

        new_status = request.data.get('status')
        if new_status not in ResturantOrder.ResturantOrderStatus.values:
            return self.send_response(success=False, message="Invalid status.", status_code=status.HTTP_400_BAD_REQUEST)

        old_status = order.status

        with transaction.atomic():
            order.status = new_status
            order.save()

            # CASE 1: Status changed to PREPARING
            if new_status == 'PREPARING' and old_status != 'PREPARING':
                Notification.objects.create(
                    recipient=order.customer,
                    notification_type='ORDER_UPDATE',
                    title="Order Update",
                    message=f"The restaurant is now preparing your order {order.order_id}.",
                    data={"order_id": order.order_id, "status": "PREPARING"}
                )

            # CASE 2: Status changed to READY (Trigger Courier Search)
            if new_status == 'READY' and old_status != 'READY':
                # Notify Customer
                Notification.objects.create(
                    recipient=order.customer,
                    notification_type='ORDER_UPDATE',
                    title="Order Ready!",
                    message=f"Your order from {order.merchant.shop_name} is ready for pickup.",
                    data={"order_id": order.order_id, "status": "READY"}
                )

                # Create Delivery Task
                restaurant_order_type = ContentType.objects.get_for_model(order)
                task, created = DeliveryTask.objects.get_or_create(
                    content_type=restaurant_order_type,
                    object_id=order.id,
                    defaults={
                        'status': DeliveryTask.TaskStatus.AVAILABLE,
                        'delivery_boy_fee': order.delivery_fee
                    }
                )
                
                if created:
                    from user_locations.models import DeliveryLiveLocation
                    # Find Near Delivery Boys (Couriers)
                    active_locations = DeliveryLiveLocation.objects.select_related('delivery_boy__user').all()
                    
                    restaurant_lat = order.merchant.latitude
                    restaurant_lon = order.merchant.longitude
                    
                    nearby_couriers = []
                    for loc in active_locations:
                        courier_user = loc.delivery_boy.user
                        
                        is_busy = DeliveryTask.objects.filter(
                            courier=courier_user, 
                            status__in=[DeliveryTask.TaskStatus.ACCEPTED, DeliveryTask.TaskStatus.PICKED_UP]
                        ).exists()
                        
                        if not is_busy:
                            dist = calculate_distance(
                                float(restaurant_lat), float(restaurant_lon), 
                                float(loc.latitude), float(loc.longitude)
                            )
                            if dist <= 5.0:  # 5km radius
                                nearby_couriers.append((courier_user, dist))
 
                    # Notify Nearby Couriers
                    for courier_user, dist in nearby_couriers:
                        Notification.objects.create(
                            recipient=courier_user,
                            notification_type='DELIVERY_TASK',
                            title="New Delivery Available",
                            message=f"New pickup at {order.merchant.shop_name} ({round(dist, 2)}km away)",
                            data={
                                "task_id": task.task_id,
                                "order_id": order.order_id,
                                "distance": dist
                            }
                        )

        return self.send_response(
            success=True, 
            message=f"Order status updated to {new_status}.",
            data={"order_id": order.order_id, "status": order.status}
        )
        
class MerchantUpdateOrderStatusView(BaseAPIView):
    """
    Merchant updates order status. 
    If status becomes ON_THE_WAY, the DeliveryTask becomes PICKED_UP.
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, order_id):
        # 1. Get the order and verify ownership
        order = get_object_or_404(ResturantOrder, order_id=order_id)
        
        if order.merchant.user != request.user:
            return self.send_response(
                success=False, 
                message="Unauthorized.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        new_status = request.data.get('status')
        valid_statuses = [s[0] for s in ResturantOrder.ResturantOrderStatus.choices]

        if new_status not in valid_statuses:
            return self.send_response(
                success=False, 
                message="Invalid status.", 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. Update Order Status
        order.status = new_status
        order.save()

        # 3. Synchronize with DeliveryTask
        # If order is ON_THE_WAY, DeliveryTask must be PICKED_UP
        if new_status == ResturantOrder.ResturantOrderStatus.ON_THE_WAY:
            restaurant_order_type = ContentType.objects.get_for_model(order)
            task = DeliveryTask.objects.filter(content_type=restaurant_order_type, object_id=order.id).first()
            if task:
                task.status = DeliveryTask.TaskStatus.PICKED_UP
                task.save()

        return self.send_response(
            success=True,
            message=f"Order updated to {new_status}.",
            data={"order_id": order.order_id, "status": order.status}
        )


# ==========================================
#  RESTAURANT MERCHANT DASHBOARD
# ==========================================

from django.db.models import Avg, Count, Sum, Q
from datetime import timedelta
from django.utils.timezone import localdate

class RestaurantMerchantDashboardAPIView(BaseAPIView):
    """
    Dashboard for Restaurant merchants.
    Returns: today's orders, active orders, total revenue, 
    revenue growth, average rating, and recent orders.
    """
    permission_classes = [permissions.IsAuthenticated, IsRestaurantMerchant]

    def get(self, request):
        merchant_profile = request.user.merchant_profile
        today = localdate()
        yesterday = today - timedelta(days=1)

        # 1. Today's Orders (paid orders created today)
        todays_orders = ResturantOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True,
            created_at__date=today
        ).count()

        # 2. Active Orders (non-terminal statuses)
        active_orders = ResturantOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True,
            status__in=['PENDING', 'CONFIRMED', 'PREPARING', 'READY', 'ASSIGNED', 'ON_THE_WAY']
        ).count()

        # 3. Total Revenue (all-time paid orders)
        total_revenue = ResturantOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True
        ).aggregate(total=Sum('total_amount'))['total'] or 0.0

        # Revenue growth: today vs yesterday
        revenue_today = ResturantOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True,
            created_at__date=today
        ).aggregate(total=Sum('total_amount'))['total'] or 0.0

        revenue_yesterday = ResturantOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True,
            created_at__date=yesterday
        ).aggregate(total=Sum('total_amount'))['total'] or 0.0

        if revenue_yesterday > 0:
            growth_pct = round(((revenue_today - revenue_yesterday) / revenue_yesterday) * 100, 1)
        else:
            growth_pct = 0.0

        # 4. Average Rating (across all food items belonging to this merchant)
        avg_rating = FoodReview.objects.filter(
            food__merchant=merchant_profile
        ).aggregate(avg=Avg('rating'))['avg']
        avg_rating = round(avg_rating, 1) if avg_rating else 0.0

        # 5. Recent Orders (last 10)
        recent_orders = ResturantOrder.objects.filter(
            merchant=merchant_profile
        ).order_by('-created_at')[:10]

        orders_data = []
        for order in recent_orders:
            orders_data.append({
                "order_id": order.order_id,
                "customer_name": order.customer.full_name,
                "customer_phone": order.customer.phone_number,
                "total_amount": float(order.total_amount),
                "delivery_fee": float(order.delivery_fee),
                "status": order.status,
                "is_paid": order.is_paid,
                "created_at": order.created_at,
                "items_count": order.items.count(),
            })

        data = {
            "merchant_name": merchant_profile.shop_name,
            "logo": request.build_absolute_uri(merchant_profile.logo.url) if merchant_profile.logo else None,
            "average_rating": avg_rating,
            "stats": {
                "todays_orders": todays_orders,
                "active_orders": active_orders,
                "total_revenue": float(total_revenue),
                "revenue_today": float(revenue_today),
                "revenue_growth_percentage": growth_pct,
            },
            "recent_orders": orders_data,
        }

        return self.send_response(
            success=True,
            message="Restaurant dashboard data retrieved successfully.",
            data=data
        )