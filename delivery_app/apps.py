from django.apps import AppConfig


class DeliveryAppConfig(AppConfig):
    name = 'delivery_app'

    def ready(self):
        import delivery_app.signals
