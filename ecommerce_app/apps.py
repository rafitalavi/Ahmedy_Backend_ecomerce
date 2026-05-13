# ecommerce_app/apps.py
from django.apps import AppConfig

class EcommerceAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'ecommerce_app'

    def ready(self):
        # This line is mandatory to make the signal work!
        import ecommerce_app.signals