# notifications/consumers.py
import json
from channels.generic.websocket import AsyncWebsocketConsumer

class NotificationConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.user = self.scope["user"]
        print(f"[WS-CONSUMER] connect() called. User: {self.user}, authenticated: {self.user.is_authenticated}")
        if self.user.is_authenticated:
            self.room_group_name = f"user_{self.user.id}_notifications"
            print(f"[WS-CONSUMER] Joining group: {self.room_group_name}")
            # Join user-specific room
            await self.channel_layer.group_add(self.room_group_name, self.channel_name)
            await self.accept()
            print(f"[WS-CONSUMER] WebSocket accepted for user {self.user.id}")
        else:
            print(f"[WS-CONSUMER] User not authenticated, closing connection. scope user: {self.scope.get('user')}")
            await self.close()

    async def disconnect(self, close_code):
        print(f"[WS-CONSUMER] disconnect() called. close_code={close_code}")
        if hasattr(self, 'room_group_name'):
            await self.channel_layer.group_discard(self.room_group_name, self.channel_name)

    async def send_notification(self, event):
        print(f"[WS-CONSUMER] send_notification() called with event: {event}")
        # This sends data to the actual WebSocket
        await self.send(text_data=json.dumps(event["payload"]))
        print(f"[WS-CONSUMER] Notification sent to WebSocket client")