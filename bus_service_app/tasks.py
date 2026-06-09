from celery import shared_task
from django.utils import timezone
from .models import Trip

@shared_task
def manage_trip_status_lifecycle():
    # Use timezone-aware 'now' to match Django's DateTimeField
    now = timezone.now()
    current_time = now.time()
    current_date = now.date()

    # 1. START TRIPS (Scheduled -> Ongoing)
    # Check trips scheduled for today that are still 'SCHEDULED'
    scheduled_trips = Trip.objects.filter(
        status='SCHEDULED',
        is_active=True,
        trip_date=current_date
    )

    for trip in scheduled_trips:
        # Find the very first pickup point by the 'order' field
        first_pickup = trip.points.filter(point_type='PICKUP').order_by('order').first()
        
        # If current time is past the 1st pickup time, start the trip
        if first_pickup and current_time >= first_pickup.time:
            trip.status = 'ONGOING'
            trip.save(update_fields=['status'])

    # 2. COMPLETE TRIPS (Ongoing -> Completed)
    # Check trips currently marked as 'ONGOING'
    ongoing_trips = Trip.objects.filter(
        status='ONGOING',
        is_active=True
    )

    for trip in ongoing_trips:
        # Find the very last drop-off point by the 'order' field
        last_dropoff = trip.points.filter(point_type='DROPOFF').order_by('order').last()
        
        if last_dropoff:
            # Logic: If the trip date was yesterday, it's definitely done.
            # If it's today, check if current time is past the last drop-off.
            if trip.trip_date < current_date:
                trip.status = 'COMPLETED'
                trip.save(update_fields=['status'])
            elif trip.trip_date == current_date and current_time >= last_dropoff.time:
                trip.status = 'COMPLETED'
                trip.save(update_fields=['status'])

    # 3. CLEAN UP STALE TRIPS (Scheduled but date already passed -> Completed)
    stale_trips = Trip.objects.filter(
        status='SCHEDULED',
        is_active=True,
        trip_date__lt=current_date
    )
    stale_trips.update(status='COMPLETED')