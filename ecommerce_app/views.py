import json
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from django.db.models import Q


from .models import (
    Category, Product, Color, ProductAttribute, 
    AttributeValue, ProductImage, ProductVariant , product_review
)
from .serializers import (
    CategorySerializer, ProductDataSerializer, 
    ProductDetailSerializer, ProductCreateSerializer , ProductReviewSerializer
)
from .utils import BaseAPIView , StandardResultsSetPagination , IsEcommerceMerchant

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

# --- Views ---

class CategoryViewSet(BaseAPIView):
    def get(self, request):
        categories = Category.objects.all()
        serializer = CategorySerializer(categories, many=True)
        return self.send_response(data=serializer.data)

class ProductStepOneAPIView(EcomMerchantBaseView):
    def post(self, request):
        if not self.check_permissions(request): return self.permission_denied_response()
        
        serializer = ProductCreateSerializer(data=request.data)
        if serializer.is_valid():
            # SECURITY: Assign product to this merchant
            product = serializer.save(merchant=request.user.merchant_profile)

            # --- Handle Colors ---
            colors_raw = request.data.get('colors', [])
            colors_data = json.loads(colors_raw) if isinstance(colors_raw, str) else colors_raw
            if isinstance(colors_data, dict): colors_data = [colors_data]

            for c in (colors_data or []):
                Color.objects.get_or_create(
                    hex_code=c.get('hex_code'), 
                    defaults={'name': c.get('name', c.get('hex_code'))}
                )

            # --- Handle Attributes ---
            attrs_raw = request.data.get('attributes', [])
            attributes_data = json.loads(attrs_raw) if isinstance(attrs_raw, str) else attrs_raw
            if isinstance(attributes_data, dict): attributes_data = [attributes_data]

            for attr_data in (attributes_data or []):
                attribute_obj = ProductAttribute.objects.create(product=product, name=attr_data.get('name'))
                for val in attr_data.get('values', []):
                    AttributeValue.objects.create(attribute=attribute_obj, value=val)

            return self.send_response(data={"product_id": product.id}, message="Base product created.")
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
        except:
            return self.send_response(message="Invalid JSON format", status_code=400)

        created_variants = []
        with transaction.atomic():
            for index, v_data in enumerate(variants_list or []):
                if isinstance(v_data, str): v_data = json.loads(v_data)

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
    """
    Deletes a specific product variant (Option block).
    URL: /api/ecommerce/variants/<int:variant_id>/delete/
    """
    def delete(self, request, variant_id):
        user = request.user
        if not self.check_permissions(request): return self.permission_denied_response()
        
        try:
            # 1. Find the variant
            variant = ProductVariant.objects.get(id=variant_id)
            
            # 2. Perform the delete
            # Note: This will also delete related ProductImage records 
            # due to the CASCADE relationship in your models.
            variant.delete()
            
            return self.send_response(
                data=None,
                message="Variant and its associated images deleted successfully",
                status_code=status.HTTP_200_OK # Or 204_NO_CONTENT
            )
            
        except ProductVariant.DoesNotExist:
            return self.send_response(
                data=None,
                message="Variant not found",
                status_code=status.HTTP_404_NOT_FOUND
            )


class ProductFullDetailAPIView(EcomMerchantBaseView):
    def get(self, request, product_id):
        if not self.check_permissions(request): return self.permission_denied_response()
        
        # SECURITY: Filter by merchant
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
            # ... (Existing Color/Attribute update logic is fine, it uses the 'product' instance we verified)
            return self.send_response(data={"product_id": product.id}, message="Updated successfully.")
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
        
        # SECURITY: Only show THIS merchant's products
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

        if rating is None or not (1 <= int(rating) <= 5):
            return self.send_response(message="Rating must be an integer between 1 and 5.", status_code=400)

        review = product_review.objects.create(
            product=product,
            user=user,
            rating=int(rating),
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

        if rating is not None and not (1 <= int(rating) <= 5):
            return self.send_response(message="Rating must be an integer between 1 and 5.", status_code=400)

        if rating is not None:
            review.rating = int(rating)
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
    
    
    
class ProductDetailForCustomerAPIView(BaseAPIView):
    def get(self, request, product_id):
        product = get_object_or_404(Product.objects.select_related('category').prefetch_related(
            'attributes__values', 'variants__color', 'variants__other_attributes'
        ), id=product_id, is_active=True)
        serializer = ProductDetailSerializer(product)
        return self.send_response(data=serializer.data)
    
