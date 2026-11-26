from django.apps import AppConfig


class SchedulingQueuesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'scheduling_queues'
    verbose_name = 'Appointments & Patient Flow Queuing'

    def ready(self):
        # Connect signal handlers
        import scheduling_queues.signals
