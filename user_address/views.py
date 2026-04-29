from django.shortcuts import get_object_or_404
from django.db.models import Q
from rest_framework import permissions, status

from .models import UserAddress
from .serializers import UserAddressSerializer
from .utils import BaseAPIView, StandardResultsSetPagination


class UserAddressListCreateAPIView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        queryset = UserAddress.objects.filter(
            user=request.user
        ).order_by("-created_at")

        search = request.query_params.get("search")

        if search:
            queryset = queryset.filter(
                Q(address_label__icontains=search) |
                Q(full_address__icontains=search)
            )

        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(
            queryset,
            request
        )

        serializer = UserAddressSerializer(
            page,
            many=True
        )

        return paginator.get_paginated_response({
            "success": True,
            "message": "Addresses fetched successfully",
            "results": serializer.data
        })


    def post(self, request):
        serializer = UserAddressSerializer(
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():
            serializer.save()

            return self.send_response(
                success=True,
                message="Address created successfully",
                data=serializer.data,
                status_code=status.HTTP_201_CREATED
            )

        return self.send_response(
            success=False,
            message="Validation failed",
            data=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST
        )



class UserAddressDetailAPIView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]


    def get_object(self, user, pk):
        return get_object_or_404(
            UserAddress,
            pk=pk,
            user=user
        )


    def get(self, request, pk):
        obj = self.get_object(
            request.user,
            pk
        )

        serializer = UserAddressSerializer(obj)

        return self.send_response(
            True,
            "Address fetched successfully",
            serializer.data
        )


    def put(self, request, pk):
        obj = self.get_object(
            request.user,
            pk
        )

        serializer = UserAddressSerializer(
            obj,
            data=request.data,
            context={"request": request}
        )

        if serializer.is_valid():
            serializer.save()

            return self.send_response(
                True,
                "Address updated successfully",
                serializer.data
            )

        return self.send_response(
            False,
            "Validation failed",
            serializer.errors,
            status.HTTP_400_BAD_REQUEST
        )


    def patch(self, request, pk):
        obj = self.get_object(
            request.user,
            pk
        )

        serializer = UserAddressSerializer(
            obj,
            data=request.data,
            partial=True,
            context={"request": request}
        )

        if serializer.is_valid():
            serializer.save()

            return self.send_response(
                True,
                "Address partially updated successfully",
                serializer.data
            )

        return self.send_response(
            False,
            "Validation failed",
            serializer.errors,
            status.HTTP_400_BAD_REQUEST
        )


    def delete(self, request, pk):
        obj = self.get_object(
            request.user,
            pk
        )

        obj.delete()

        return self.send_response(
            True,
            "Address deleted successfully"
        )