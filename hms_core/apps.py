import sys
from django.apps import AppConfig


class HmsCoreConfig(AppConfig):
    name = 'hms_core'

    def ready(self):
        # Connect signals for universal patient auto-creation on user creation
        import hms_core.signals

        # Auto-initialize APScheduler background tasks when server starts
        if any(cmd in sys.argv for cmd in ['runserver', 'run_scheduler']):
            from .scheduler import start_hms_scheduler
            start_hms_scheduler()
