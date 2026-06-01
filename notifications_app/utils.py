
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10                  # Default products per page
    page_size_query_param = 'page_size'
    max_page_size = 100



class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "errors": data if not success else None
        }, status=status_code)




def send_push_notification(user, title, message, data_payload=None, notification_type=None):
    """
    Send a push notification to ALL registered FCM devices for the given user.
    Automatically cleans up stale/invalid device tokens.
    """
    import logging
    from firebase_admin import messaging
    from fcm_token_app.models import FCMDevice

    logger = logging.getLogger(__name__)

    devices = FCMDevice.objects.filter(user=user)
    if not devices.exists():
        logger.info(f"[FCM] No devices registered for user {user.id}, skipping push.")
        return

    # Stringify all values in data payload — FCM requires string values
    str_data = {}
    if data_payload:
        str_data = {k: str(v) for k, v in data_payload.items()}
    if notification_type:
        str_data['notification_type'] = str(notification_type)

    # Build one Message per device token
    messages = []
    device_list = list(devices)  # snapshot so we can index later
    for device in device_list:
        msg = messaging.Message(
            notification=messaging.Notification(
                title=title,
                body=message,
            ),
            data=str_data,
            token=device.device_token,
            # Platform-specific config
            android=messaging.AndroidConfig(
                priority='high',
                notification=messaging.AndroidNotification(
                    sound='default',
                    channel_id='default',
                ),
            ),
            apns=messaging.APNSConfig(
                payload=messaging.APNSPayload(
                    aps=messaging.Aps(
                        sound='default',
                        badge=1,
                    ),
                ),
            ),
        )
        messages.append(msg)

    # Send in batch (up to 500 per call — well within typical usage)
    try:
        response = messaging.send_each(messages)
        logger.info(
            f"[FCM] Sent to {user.id}: "
            f"{response.success_count} success, {response.failure_count} failures"
        )

        # Clean up stale tokens
        stale_ids = []
        for idx, send_response in enumerate(response.responses):
            if send_response.exception is not None:
                error_code = send_response.exception.code
                # Remove tokens that Firebase reports as invalid
                if error_code in (
                    'NOT_FOUND',
                    'UNREGISTERED',
                    'INVALID_ARGUMENT',
                ):
                    stale_ids.append(device_list[idx].id)
                    logger.warning(
                        f"[FCM] Removing stale token for device "
                        f"{device_list[idx].id}: {error_code}"
                    )
                else:
                    logger.error(
                        f"[FCM] Error sending to device {device_list[idx].id}: "
                        f"{send_response.exception}"
                    )

        if stale_ids:
            FCMDevice.objects.filter(id__in=stale_ids).delete()
            logger.info(f"[FCM] Cleaned up {len(stale_ids)} stale device(s).")

    except Exception as e:
        logger.error(f"[FCM] Batch send failed for user {user.id}: {e}")