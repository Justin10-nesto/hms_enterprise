from django.shortcuts import render
from django.http import JsonResponse
from scheduling_queues.services import QueueService


def live_tv_display(request):
    """
    Full-Screen High-Contrast Waiting Room TV Display Board.
    Designed for lobby screens with audio chime alerts and big bold token typography.
    """
    dept = request.GET.get('dept', '').strip() or None
    state = QueueService.get_live_queue_state(department=dept)
    return render(request, 'scheduling/live_tv_display.html', {
        'state': state,
        'department': dept,
    })


def api_queue_state(request):
    """
    Lightweight JSON endpoint polled every few seconds by TV display screens
    to trigger sound chimes and screen updates seamlessly.
    """
    dept = request.GET.get('dept', '').strip() or None
    data = QueueService.get_live_queue_state(department=dept)
    return JsonResponse(data)
