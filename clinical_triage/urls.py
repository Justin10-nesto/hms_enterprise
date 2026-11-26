from django.urls import path
from . import views

urlpatterns = [
    path('queue/', views.triage_queue, name='triage_queue'),
    path('intake/<str:mrn>/', views.triage_intake, name='triage_intake'),
    path('<int:session_id>/', views.triage_detail, name='triage_detail'),
    path('<int:session_id>/vitals/new/', views.triage_re_evaluate, name='triage_re_evaluate'),
    path('<int:session_id>/override/', views.triage_override, name='triage_override'),
    path('<int:session_id>/discharge/', views.triage_discharge, name='triage_discharge'),
]
