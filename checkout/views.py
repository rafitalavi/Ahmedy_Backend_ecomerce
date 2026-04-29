from django.shortcuts import render
from django.shortcuts import get_object_or_404
# Create your views here.
# orders/views.py
from .utils import BaseAPIView
from .serializers import CartItemSerializer
from .models import CartItem
from rest_framework import permissions
from decimal import Decimal

# ecommerce checkout


class CartManagerAPIView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Fetch Full Cart Summary with Math for UI"""
        items = CartItem.objects.filter(user=request.user).select_related('product', 'variant', 'color')
        serializer = CartItemSerializer(items, many=True)
        
        subtotal = sum(item['item_total'] for item in serializer.data)
        delivery_charge = Decimal('40.00') # Replace with your dynamic distance logic
        
        data = {
            "items": serializer.data,
            "summary": {
                "total_products": items.count(),
                "subtotal": subtotal,
                "delivery_charge": delivery_charge,
                "total": subtotal + delivery_charge,
                "currency": items.first().product.merchant.country.currency_code if items.exists() else "KES"
            }
        }
        return self.send_response(data=data, message="Cart synchronized.")

    def post(self, request):
        """ADD / INCREMENT"""
        product_id = request.data.get('product_id')
        variant_id = request.data.get('variant_id')
        color_id = request.data.get('color_id')
        instruction = request.data.get('instruction', "")

        item, created = CartItem.objects.get_or_create(
            user=request.user, product_id=product_id, 
            variant_id=variant_id, color_id=color_id,
            defaults={'instruction': instruction}
        )
        if not created:
            item.quantity += 1
            item.save()

        self.sync_and_broadcast(request.user)
        return self.send_response(message="Added to cart.")

    def patch(self, request):
        """DECREMENT / REMOVE ONE"""
        item = get_object_or_404(CartItem, id=request.data.get('cart_item_id'), user=request.user)
        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            item.delete()
        
        self.sync_and_broadcast(request.user)
        return self.send_response(message="Quantity updated.")

    def delete(self, request):
        """CLEAR ALL"""
        CartItem.objects.filter(user=request.user).delete()
        self.sync_and_broadcast(request.user)
        return self.send_response(message="Cart cleared.")

    def sync_and_broadcast(self, user):
        """Universal Socket Broadcast"""
        from channels.layers import get_channel_layer
        from asgiref.sync import async_to_sync
        
        count = CartItem.objects.filter(user=user).count()
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            f"user_cart_{user.id}",
            {"type": "cart_update", "data": {"count": count, "refresh": True}}
        )