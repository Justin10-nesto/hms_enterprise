from django.apps import AppConfig


class ClinicalTriageConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'clinical_triage'
    verbose_name = 'Clinical Triage & Early Warning Scoring'

    def ready(self):
        import clinical_triage.signals
