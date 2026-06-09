import json
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from django.db.models import Q
from delivery_app.models import DeliveryTask
from django.contrib.contenttypes.models import ContentType
from rest_framework.permissions import IsAuthenticated
from orders.models import EcommerceOrder
from rest_framework import permissions
from .models import (
    Category, Product, Color, ProductAttribute, 
    AttributeValue, ProductImage, ProductVariant , product_review
)
from .serializers import (
    CategorySerializer, ProductDataSerializer, 
    ProductDetailSerializer, ProductCreateSerializer , ProductReviewSerializer
)
from .utils import BaseAPIView , StandardResultsSetPagination , IsEcommerceMerchant
from rest_framework.views import APIView
class EcomMerchantBaseView(BaseAPIView):
    """Helper base class to ensure only E-Commerce merchants proceed."""
    def check_permissions(self, request):
        user = request.user
        if not (user.is_authenticated and 
                hasattr(user, 'merchant_profile') and 
                user.merchant_profile.merchant_type == 'ECOMMERCE'):
            return False
        return True

    def permission_denied_response(self):
        return self.send_response(
            message="Access denied. Only E-Commerce merchants allowed.", 
            status_code=status.HTTP_403_FORBIDDEN
        )
class CategoryViewSet(BaseAPIView):
    def get(self, request):
        # # 1. Get the merchant profile linked to the logged-in user
        # merchant_profile = getattr(request.user, 'merchant_profile', None)
        
        # if not merchant_profile:
        #     return self.send_response(
        #         message="No merchant profile found for this account.", 
        #         status_code=403
        #     )
            
        # 2. Filter categories that contain products belonging to this merchant.
        # We use .distinct() so the same category isn't duplicated in the list.
        categories = Category.objects.all()
        
        serializer = CategorySerializer(categories, many=True)
        return self.send_response(data=serializer.data)

# class CategoryViewSet(BaseAPIView):
#     def get(self, request):
#         categories = Category.objects.all()
#         serializer = CategorySerializer(categories, many=True)
#         return self.send_response(data=serializer.data)

class ProductStepOneAPIView(EcomMerchantBaseView):
    def post(self, request):
        if not self.check_permissions(request): 
            return self.permission_denied_response()
        
        # 1. Get the Merchant Profile from the authenticated user
        merchant_profile = getattr(request.user, 'merchant_profile', None)
        
        if not merchant_profile:
            return self.send_response(
                message="Only registered merchants can create products.", 
                status_code=403
            )

        serializer = ProductCreateSerializer(data=request.data)
        
        if serializer.is_valid():
            # 2. Add the merchant explicitly during the save process
            # This bypasses the need for 'merchant' to be in the Serializer fields
            product = serializer.save(merchant=merchant_profile)

            # --- Process Colors ---
            colors_raw = request.data.get('colors', [])
            colors_data = json.loads(colors_raw) if isinstance(colors_raw, str) else colors_raw
            if isinstance(colors_data, dict):
                colors_data = [colors_data]
            if not isinstance(colors_data, list):
                colors_data = []

            for c in (colors_data or []):
                if isinstance(c, str):
                    try:
                        c = json.loads(c)
                    except ValueError:
                        continue
                if not isinstance(c, dict):
                    continue
                hex_code = c.get('hex_code')
                if not hex_code:
                    continue
                Color.objects.get_or_create(
                    hex_code=hex_code,
                    defaults={'name': c.get('name', hex_code)}
                )

            # --- Process Attributes ---
            attrs_raw = request.data.get('attributes', [])
            attributes_data = json.loads(attrs_raw) if isinstance(attrs_raw, str) else attrs_raw
            if isinstance(attributes_data, dict):
                attributes_data = [attributes_data]
            if not isinstance(attributes_data, list):
                attributes_data = []

            for attr_data in (attributes_data or []):
                if isinstance(attr_data, str):
                    try:
                        attr_data = json.loads(attr_data)
                    except ValueError:
                        continue
                if not isinstance(attr_data, dict):
                    continue
                attribute_obj = ProductAttribute.objects.create(
                    product=product, 
                    name=attr_data.get('name')
                )
                for val in attr_data.get('values', []):
                    AttributeValue.objects.create(attribute=attribute_obj, value=val)

            return self.send_response(
                data={"product_id": product.id, "id": product.id}, 
                message="Base product created and linked to your merchant profile."
            )
            
        return self.send_response(data=serializer.errors, status_code=400)


class ProductDetailAPIView(BaseAPIView):
    def get(self, request, product_id):
        user = request.user
        if not hasattr(user, 'merchant_profile') or user.merchant_profile.merchant_type != 'ECOMMERCE':
            return self.send_response(message="Only E-Commerce merchants can access product details", status_code=403)
        try:
            product = Product.objects.get(id=product_id)
            serializer = ProductDataSerializer(product)
            return self.send_response(
                data=serializer.data, 
                message="Product data retrieved successfully"
            )
        except Product.DoesNotExist:
            return self.send_response(
                data=None, 
                message="Product not found", 
                status_code=status.HTTP_404_NOT_FOUND
            )

            
class ProductVariantCreateAPIView(EcomMerchantBaseView):
    def post(self, request, product_id):
        if not self.check_permissions(request): return self.permission_denied_response()
        
        # SECURITY: Ensure the merchant owns this product
        product = get_object_or_404(Product, id=product_id, merchant=request.user.merchant_profile)

        variants_raw = request.data.get('variants')
        try:
            data = json.loads(variants_raw) if isinstance(variants_raw, str) else variants_raw
            variants_list = [data] if isinstance(data, dict) else data
        except ValueError:
            return self.send_response(message="Invalid JSON format", status_code=400)

        if not isinstance(variants_list, list):
            variants_list = []

        # Validate all variants first to avoid DB IntegrityErrors
        for index, v_data in enumerate(variants_list or []):
            if isinstance(v_data, str):
                try:
                    v_data = json.loads(v_data)
                except ValueError:
                    return self.send_response(
                        message=f"Invalid JSON string at index {index}.",
                        status_code=400
                    )
            if not isinstance(v_data, dict):
                return self.send_response(
                    message=f"Variant at index {index} must be an object.",
                    status_code=400
                )

            color_id = v_data.get('color_id')
            if color_id:
                if not Color.objects.filter(id=color_id).exists():
                    return self.send_response(
                        message=f"Color ID {color_id} in variant {index} does not exist.",
                        status_code=400
                    )

            attr_ids = v_data.get('attribute_value_ids', [])
            if attr_ids:
                if not isinstance(attr_ids, list):
                    return self.send_response(
                        message=f"attribute_value_ids in variant {index} must be an array.",
                        status_code=400
                    )
                existing_count = AttributeValue.objects.filter(id__in=attr_ids).count()
                if existing_count != len(attr_ids):
                    return self.send_response(
                        message=f"One or more attribute_value_ids in variant {index} are invalid.",
                        status_code=400
                    )

        created_variants = []
        with transaction.atomic():
            for index, v_data in enumerate(variants_list or []):
                if isinstance(v_data, str):
                    v_data = json.loads(v_data)

                variant = ProductVariant.objects.create(
                    product=product,
                    stock=v_data.get('total_amount_product', 0),
                    color_id=v_data.get('color_id')
                )
                
                attr_ids = v_data.get('attribute_value_ids', [])
                if attr_ids: variant.other_attributes.set(attr_ids)

                images = request.FILES.getlist(f'images_{index}')
                for img in images:
                    ProductImage.objects.create(product=product, variant=variant, image=img)
                
                created_variants.append(variant.id)

        return self.send_response(data={"variant_ids": created_variants}, message="Variants saved.")
 
    
class ProductVariantDeleteAPIView(BaseAPIView):

    def delete(self, request, variant_id):
        user = request.user
        if not self.check_permissions(request): return self.permission_denied_response()
        
        try:
           
            variant = ProductVariant.objects.get(id=variant_id)
            
  
            variant.delete()
            
            return self.send_response(
                data=None,
                message="Variant and its associated images deleted successfully",
                status_code=status.HTTP_200_OK 
            )
            
        except ProductVariant.DoesNotExist:
            return self.send_response(
                data=None,
                message="Variant not found",
                status_code=status.HTTP_404_NOT_FOUND
            )

class ProductToggleActiveAPIView(BaseAPIView):
    """
    Allows a merchant to toggle the 'is_active' status of their own product.
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, product_id):
        # 1. Fetch the merchant profile securely
        merchant_profile = getattr(request.user, 'merchant_profile', None)
        if not merchant_profile:
            return self.send_response(
                data={}, 
                message="User does not have an associated merchant profile.", 
                status=403
            )

        # 2. Find the product, ensuring it belongs strictly to this merchant
        product = get_object_or_404(Product, id=product_id, merchant=merchant_profile)

        # 3. Toggle the boolean value
        product.is_active = not product.is_active
        product.save(update_fields=['is_active'])  # update_fields improves performance

        # 4. Return the new state
        status_string = "activated" if product.is_active else "deactivated"
        return self.send_response(
            data={
                "product_id": product.id,
                "is_active": product.is_active
            },
            message=f"Product has been successfully {status_string}."
        )



class ProductFullDetailAPIView(EcomMerchantBaseView):
    def get(self, request, product_id):
        if not self.check_permissions(request): return self.permission_denied_response()
        
    
        product = get_object_or_404(
            Product.objects.select_related('category').prefetch_related(
                'attributes__values', 'variants__color', 'variants__other_attributes'
            ), 
            id=product_id, merchant=request.user.merchant_profile
        )
        serializer = ProductDetailSerializer(product)
        return self.send_response(data=serializer.data)

class ProductEditAPIView(EcomMerchantBaseView):
    @transaction.atomic
    def patch(self, request, product_id):
        if not self.check_permissions(request): return self.permission_denied_response()
        
        product = get_object_or_404(Product, id=product_id, merchant=request.user.merchant_profile)
        serializer = ProductCreateSerializer(product, data=request.data, partial=True)
        
        if serializer.is_valid():
            product = serializer.save()
           
            return self.send_response(
                data={"product_id": product.id, "id": product.id}, 
                message="Updated successfully."
            )
        return self.send_response(data=serializer.errors, status_code=400)

class ProductDeleteAPIView(EcomMerchantBaseView):
    def delete(self, request, product_id):
        if not self.check_permissions(request): return self.permission_denied_response()
        
        product = get_object_or_404(Product, id=product_id, merchant=request.user.merchant_profile)
        product.delete()
        return self.send_response(message="Product and all associated data deleted.")

class ProductsListAPIView(EcomMerchantBaseView):
    def get(self, request):
        if not self.check_permissions(request): return self.permission_denied_response()
        
      
        products = Product.objects.filter(merchant=request.user.merchant_profile, is_active=True)
        serializer = ProductDetailSerializer(products, many=True)
        return self.send_response(data=serializer.data)





class ProductReviewCreateAPIView(BaseAPIView):
    def post(self, request, product_id):
        user = request.user
        if not user.is_authenticated:
            return self.send_response(message="Authentication required to review products.", status_code=401)
        
        product = get_object_or_404(Product, id=product_id, is_active=True)
        
        rating = request.data.get('rating')
        comment = request.data.get('comment', '')

        try:
            rating_val = round(float(rating))
        except (ValueError, TypeError):
            return self.send_response(message="Rating must be a number between 1 and 5.", status_code=400)

        if not (1 <= rating_val <= 5):
            return self.send_response(message="Rating must be between 1 and 5.", status_code=400)

        review = product_review.objects.create(
            product=product,
            user=user,
            rating=rating_val,
            comment=comment
        )
        return self.send_response(data={"review_id": review.id}, message="Review submitted successfully.")
    
    
    
class ProductReviewsListAPIView(BaseAPIView):
    def get(self, request, product_id):
        product = get_object_or_404(Product, id=product_id, is_active=True)
        reviews = product.reviews.select_related('user').all()
        serializer = ProductReviewSerializer(reviews, many=True)
        return self.send_response(data=serializer.data)
    
class ProductReviewEditAPIView(BaseAPIView):
    def patch(self, request, review_id):
        user = request.user
        if not user.is_authenticated:
            return self.send_response(message="Authentication required to edit reviews.", status_code=401)
        
        review = get_object_or_404(product_review, id=review_id, user=user)
        
        rating = request.data.get('rating')
        comment = request.data.get('comment')

        if rating is not None:
            try:
                rating_val = round(float(rating))
            except (ValueError, TypeError):
                return self.send_response(message="Rating must be a number between 1 and 5.", status_code=400)
            if not (1 <= rating_val <= 5):
                return self.send_response(message="Rating must be between 1 and 5.", status_code=400)
            review.rating = rating_val
        if comment is not None:
            review.comment = comment
        review.save()

        return self.send_response(data={"review_id": review.id}, message="Review updated successfully.")
class ProductReviewDeleteAPIView(BaseAPIView):
    def delete(self, request, review_id):
        user = request.user
        if not user.is_authenticated:
            return self.send_response(message="Authentication required to delete reviews.", status_code=401)
        
        review = get_object_or_404(product_review, id=review_id, user=user)
        review.delete()
        return self.send_response(message="Review deleted successfully.")
    


class ProductlistForCustomerAPIView(BaseAPIView):
    def get(self, request):
        # 1. Base QuerySet: Start with all active products
        queryset = Product.objects.filter(is_active=True).select_related(
            'category'
        ).prefetch_related(
            'variants__color', 
            'variants__other_attributes'
        )

        # --- 2. SEARCH & CATEGORY ---
        search_query = request.query_params.get('name')
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) | 
                Q(description__icontains=search_query)
            )

        category_query = request.query_params.get('category')
        if category_query:
            queryset = queryset.filter(category__name__iexact=category_query)

        # --- 3. PRICE RANGE FILTERing (New) ---
        min_price = request.query_params.get('min_price')
        max_price = request.query_params.get('max_price')

        if min_price:
            queryset = queryset.filter(base_price__gte=min_price)
        if max_price:
            queryset = queryset.filter(base_price__lte=max_price)

        # --- 4. SORTING (New) ---
        # Options: 'price_asc' (Low to High), 'price_desc' (High to Low)
        sort_by = request.query_params.get('sort_by')
        
        if sort_by == 'price_asc':
            queryset = queryset.order_by('base_price')
        elif sort_by == 'price_desc':
            queryset = queryset.order_by('-base_price')
        else:
            # Default sorting: Newest first
            queryset = queryset.order_by('-created_at')

        # --- 5. PAGINATION ---
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = ProductDetailSerializer(page, many=True)
            return self.send_response(
                data={
                    "count": paginator.page.paginator.count,
                    "next": paginator.get_next_link(),
                    "previous": paginator.get_previous_link(),
                    "results": serializer.data
                },
                message="Products filtered and sorted successfully"
            )

        serializer = ProductDetailSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)
    
    
class MerchantProductListAPIView(BaseAPIView):
    # Ensure only logged-in merchants can access this endpoint
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. Base QuerySet: Isolate strictly to the logged-in merchant's products
        # Note: We remove .filter(is_active=True) so merchants can see their drafts/hidden items.
        merchant_profile = getattr(request.user, 'merchant_profile', None)
        
        if not merchant_profile:
            return self.send_response(
                data={}, 
                message="User does not have an associated merchant profile.", 
                status=403
            )

        queryset = Product.objects.filter(merchant=merchant_profile).select_related(
            'category'
        ).prefetch_related(
            'variants__color', 
            'variants__other_attributes'
        )

        # --- 2. SEARCH & CATEGORY ---
        search_query = request.query_params.get('name')
        if search_query:
            queryset = queryset.filter(
                Q(name__icontains=search_query) | 
                Q(description__icontains=search_query)
            )

        category_query = request.query_params.get('category')
        if category_query:
            queryset = queryset.filter(category__name__iexact=category_query)

        # --- 3. FILTER BY STATUS (Crucial for Merchants) ---
        # Allows merchants to look specifically for 'active' or 'inactive' stock
        status_query = request.query_params.get('is_active')
        if status_query is not None:
            is_active_bool = status_query.lower() in ['true', '1']
            queryset = queryset.filter(is_active=is_active_bool)

        # --- 4. PRICE RANGE FILTERING ---
        min_price = request.query_params.get('min_price')
        max_price = request.query_params.get('max_price')

        if min_price:
            queryset = queryset.filter(base_price__gte=min_price)
        if max_price:
            queryset = queryset.filter(base_price__lte=max_price)

        # --- 5. SORTING ---
        sort_by = request.query_params.get('sort_by')
        
        if sort_by == 'price_asc':
            queryset = queryset.order_by('base_price')
        elif sort_by == 'price_desc':
            queryset = queryset.order_by('-base_price')
        elif sort_by == 'stock_asc':
            queryset = queryset.order_by('total_stock')
        elif sort_by == 'stock_desc':
            queryset = queryset.order_by('-total_stock')
        else:
            # Default sorting: Newest additions first
            queryset = queryset.order_by('-created_at')

        # --- 6. PAGINATION & RESPONSE ---
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = ProductDetailSerializer(page, many=True)
            return self.send_response(
                data={
                    "count": paginator.page.paginator.count,
                    "next": paginator.get_next_link(),
                    "previous": paginator.get_previous_link(),
                    "results": serializer.data
                },
                message="Merchant products retrieved successfully"
            )

        serializer = ProductDetailSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)


class ProductDetailForCustomerAPIView(BaseAPIView):
    def get(self, request, product_id):
        product = get_object_or_404(Product.objects.select_related('category').prefetch_related(
            'attributes__values', 'variants__color', 'variants__other_attributes'
        ), id=product_id, is_active=True)
        serializer = ProductDetailSerializer(product)
        return self.send_response(data=serializer.data)
    




# order list for ecommerce
# views.py

class EcommerceOrderStatusUpdateView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, order_id):
        order = get_object_or_404(EcommerceOrder, order_id=order_id)
        new_status = request.data.get('status')
        user = request.user

        # 1. Basic Validation
        if new_status not in EcommerceOrder.OrderStatus.values:
            return self.send_response(
                success=False,
                message="Invalid status choice.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 2. ROLE-BASED LOGIC
        
        # A) MERCHANT PORTION: Processing or Ready
        if new_status in [EcommerceOrder.OrderStatus.PROCESSING, EcommerceOrder.OrderStatus.READY]:
            if not (user.is_staff or user == order.merchant.user):
                return self.send_response(
                    success=False,
                    message="Unauthorized: Only the merchant can prepare this order.",
                    status_code=status.HTTP_403_FORBIDDEN
                )

        # B) COURIER OR MERCHANT PORTION: Shipped
        elif new_status == EcommerceOrder.OrderStatus.SHIPPED:
            is_merchant = user.is_staff or user == order.merchant.user
            
            if not is_merchant:
                # If not the merchant, must be the assigned courier
                order_ct = ContentType.objects.get_for_model(EcommerceOrder)
                task = DeliveryTask.objects.filter(
                    content_type=order_ct,
                    object_id=order.id, 
                    courier=user,
                    status=DeliveryTask.TaskStatus.ACCEPTED
                ).first()

                if not task:
                    return self.send_response(
                        success=False,
                        message="Only the merchant or the assigned courier can mark this order as Shipped.",
                        status_code=status.HTTP_403_FORBIDDEN
                    )

        # 3. SUCCESS: Save and let Signals handle the rest
        order.status = new_status
        order.save()

        return self.send_response(
            success=True,
            message=f"Order updated to {new_status}.",
            data={"order_id": order.order_id, "status": order.status}
        )
class EcommerceDeliveryStatusPatchView(BaseAPIView):
    """
    Courier uses this to mark an item as 'Picked Up' (On the Way).
    """
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, task_id):
        # 1. Get the task
        task = get_object_or_404(DeliveryTask, task_id=task_id)

        # 2. Safety Check: Is this an Ecommerce Task?
        if not hasattr(task.order, 'shipping_address'):
             return self.send_response(
                success=False,
                message="This endpoint is reserved for Ecommerce orders.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 3. Safety Check: Is this courier assigned?
        if task.courier != request.user:
            return self.send_response(
                success=False,
                message="Unauthorized. You are not the assigned courier.",
                status_code=status.HTTP_403_FORBIDDEN
            )

        # 4. State Check: Only Accepted tasks can be Shipped
        if task.status != DeliveryTask.TaskStatus.ACCEPTED:
             return self.send_response(
                success=False,
                message=f"Cannot pick up task in {task.status} status.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 5. Execute Patch: Update Order to SHIPPED
        # Note: Our signal above will handle updating the Task to PICKED_UP automatically
        order = task.order
        order.status = EcommerceOrder.OrderStatus.SHIPPED
        order.save()

        # Refresh task from DB to get the updated status from signal
        task.refresh_from_db()

        return self.send_response(
            success=True,
            message="Package picked up. You are now on the way.",
            data={
                "task_id": task.task_id,
                "order_id": order.order_id,
                "new_delivery_status": task.status, # 'PICKED_UP'
                "new_order_status": order.status    # 'SHIPPED'
            }
        )