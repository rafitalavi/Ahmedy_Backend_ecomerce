from rest_framework import serializers
from django.db import transaction
from .models import Trip, TripPoint, Bus, Seat

class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ['seat_number', 'row_index', 'column_index']

class BusSerializer(serializers.ModelSerializer):
    seats = SeatSerializer(many=True)

    class Meta:
        model = Bus
        fields = ['id', 'registration_number', 'image', 'total_seats_count', 'rows', 'columns', 'seats']

    @transaction.atomic
    def create(self, validated_data):
        seats_data = validated_data.pop('seats')
        bus = Bus.objects.create(**validated_data)
        
        # Bulk create seats for PostgreSQL efficiency
        seat_objs = [Seat(bus=bus, **seat) for seat in seats_data]
        Seat.objects.bulk_create(seat_objs)
        return bus

    @transaction.atomic
    def update(self, instance, validated_data):
        seats_data = validated_data.pop('seats', None)
        
        # Update Bus fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # If seats are provided, we replace the old configuration (Full Reset)
        if seats_data is not None:
            instance.seats.all().delete()
            seat_objs = [Seat(bus=instance, **seat) for seat in seats_data]
            Seat.objects.bulk_create(seat_objs)
            
        return instance
    


class TripPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripPoint
        fields = ['id', 'point_type', 'name', 'time', 'latitude', 'longitude', 'order']

class TripSerializer(serializers.ModelSerializer):
    points = TripPointSerializer(many=True)
    merchant = serializers.ReadOnlyField(source='merchant.id')

    class Meta:
        model = Trip
        fields = '__all__'

    @transaction.atomic
    def create(self, validated_data):
        points_data = validated_data.pop('points')
        trip = Trip.objects.create(**validated_data)
        
        # Create all Boarding and Drop-off points
        point_objs = [TripPoint(trip=trip, **point) for point in points_data]
        TripPoint.objects.bulk_create(point_objs)
        return trip

    @transaction.atomic
    def update(self, instance, validated_data):
        points_data = validated_data.pop('points', None)
        
        # Update trip core fields
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        # Replace points if provided (Full Reset Strategy)
        if points_data is not None:
            instance.points.all().delete()
            point_objs = [TripPoint(trip=instance, **point) for point in points_data]
            TripPoint.objects.bulk_create(point_objs)
            
        return instance