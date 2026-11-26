from django.urls import path
from . import views

urlpatterns = [
    path('', views.consultation_list, name='consultation_list'),
    path('start/triage/<int:triage_id>/', views.consultation_start_from_triage, name='consultation_start_from_triage'),
    path('start/patient/<str:mrn>/', views.consultation_start_direct, name='consultation_start_direct'),
    path('<int:consultation_id>/chart/', views.consultation_encounter, name='consultation_encounter'),
    path('<int:consultation_id>/detail/', views.consultation_detail, name='consultation_detail'),
    path('order/<int:order_id>/delete/', views.cpoe_order_delete, name='cpoe_order_delete'),
    path('diagnosis/<int:diag_id>/delete/', views.diagnosis_delete, name='diagnosis_delete'),
    path('anatomical/<int:finding_id>/delete/', views.anatomical_finding_delete, name='anatomical_finding_delete'),
    path('problems/<str:mrn>/', views.problem_list_manage, name='problem_list_manage'),
]
