from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('hms_core.urls')),
    path('scheduling/', include('scheduling_queues.urls')),
    path('triage/', include('clinical_triage.urls')),
    path('consultations/', include('emr_consultation.urls')),
]
