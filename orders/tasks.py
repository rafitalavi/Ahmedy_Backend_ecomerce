from celery import shared_task
from django.utils import timezone
from .models import BusBookingOrder, HotelBookingOrder

@shared_task
def auto_complete_bookings():
    now_date = timezone.now().date()

    # 1. Update BusBookingOrders to COMPLETED if the associated trip is COMPLETED
    BusBookingOrder.objects.filter(
        status__in=[
            BusBookingOrder.BookingStatus.PENDING,
            BusBookingOrder.BookingStatus.OCCUPIED,
            BusBookingOrder.BookingStatus.CONFIRMED,
        ],
        trip__status='COMPLETED'
    ).update(status=BusBookingOrder.BookingStatus.COMPLETED)

    # 2. Update HotelBookingOrders to COMPLETED if the check_out_date has passed
    HotelBookingOrder.objects.filter(
        status__in=[
            HotelBookingOrder.BookingStatus.PENDING,
            HotelBookingOrder.BookingStatus.CONFIRMED,
        ],
        check_out_date__lt=now_date
    ).update(status=HotelBookingOrder.BookingStatus.COMPLETED)
