from django.urls import path
from . import views

urlpatterns = [
    # Multi-Channel Appointments & Booking
    path('appointments/', views.booking_list, name='booking_list'),
    path('book/', views.booking_create, name='booking_create'),
    path('portal/book/', views.portal_booking_create, name='portal_booking_create'),
    path('appointments/<int:booking_id>/', views.booking_detail, name='booking_detail'),
    path('appointments/<int:booking_id>/reschedule/', views.booking_reschedule, name='booking_reschedule'),
    path('appointments/<int:booking_id>/cancel/', views.booking_cancel, name='booking_cancel'),
    path('appointments/<int:booking_id>/no-show/', views.booking_mark_noshow, name='booking_mark_noshow'),

    # Doctor Rostering & Slot Engine
    path('rosters/', views.roster_list, name='roster_list'),
    path('rosters/create/', views.roster_create, name='roster_create'),
    path('rosters/<int:schedule_id>/edit/', views.roster_edit, name='roster_edit'),
    path('rosters/<int:schedule_id>/delete/', views.roster_delete, name='roster_delete'),
    path('rosters/generate-slots/', views.slot_generator, name='slot_generator'),
    path('slots/', views.slot_list, name='slot_list'),
    path('slots/<int:slot_id>/toggle-block/', views.slot_toggle_block, name='slot_toggle_block'),

    # Waiting Room Tokens & Queuing Workstation
    path('queue/', views.queue_dashboard, name='queue_dashboard'),
    path('queue/check-in/', views.token_issue, name='token_issue'),
    path('queue/ticket/<int:token_id>/', views.token_ticket_print, name='token_ticket_print'),
    path('queue/workstation/', views.token_workstation, name='token_workstation'),
    path('queue/call-next/', views.token_call_next, name='token_call_next'),
    path('queue/token/<int:token_id>/<str:action>/', views.token_action, name='token_action'),

    # Digital Signage & Live TV Lobby Screen
    path('live-display/', views.live_tv_display, name='live_tv_display'),
    path('api/queue-state/', views.api_queue_state, name='api_queue_state'),

    # Over-Capacity Waitlist Management
    path('waitlist/', views.waitlist_list, name='waitlist_list'),
    path('waitlist/create/', views.waitlist_create, name='waitlist_create'),
    path('waitlist/<int:entry_id>/convert/', views.waitlist_convert, name='waitlist_convert'),
    path('waitlist/<int:entry_id>/cancel/', views.waitlist_cancel, name='waitlist_cancel'),
]
