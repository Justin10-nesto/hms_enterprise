from django.apps import AppConfig


class EmrConsultationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'emr_consultation'
    verbose_name = 'EMR Clinical Charting & CPOE Engine'

    def ready(self):
        import emr_consultation.signals
