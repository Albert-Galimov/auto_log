from datetime import timedelta
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.utils import timezone
from vehicles.models import Trip, Reading

User = get_user_model()

# ДЛЯ ЛЕНДИНГА
def landing_view(request):
    """Главная маркетинговая страница."""
    if request.user.is_authenticated:
        from django.shortcuts import redirect
        return redirect('web-dashboard')
    return render(request, 'landing.html')


@login_required
def dashboard_view(request):
    """Главная страница кабинета сервиса (список клиентов)."""
    user = request.user

    if user.role != 'service' or not user.service:
        return render(request, 'errors/error.html', {'message': 'Доступ только для сотрудников сервиса.'})

    service = user.service

    if not service.has_active_subscription:
        return render(request, 'web/subscription_expired.html', {'service': service})

    clients = User.objects.filter(service=service, role='client').prefetch_related('vehicles')

    return render(request, 'web/dashboard.html', {
        'service': service,
        'clients': clients,
    })


@login_required
def client_detail_view(request, client_id):
    """Детальная страница клиента с графиком (с поддержкой HTMX-фильтров)."""
    user = request.user

    if user.role != 'service' or not user.service or not user.service.has_active_subscription:
        return render(request, 'errors/error.html', {'message': 'Подписка сервиса неактивна или нет доступа.'})

    try:
        client = User.objects.get(id=client_id, service=user.service, role='client')
    except User.DoesNotExist:
        return render(request, 'errors/error.html', {'message': 'Клиент не найден.'})

    vehicle = client.vehicles.first()
    context = {'client': client, 'vehicle': vehicle, 'period': request.GET.get('period', 'all')}

    if not client.has_active_subscription:
        context['client_sub_expired'] = True
        return render(request, 'web/client_detail.html', context)

    if vehicle:
        readings = Reading.objects.filter(vehicle=vehicle, pid='05')
        period = request.GET.get('period', 'all')

        if period == 'day':
            readings = readings.filter(measured_at__gte=timezone.now() - timedelta(days=1))
        elif period == 'week':
            readings = readings.filter(measured_at__gte=timezone.now() - timedelta(days=7))

        readings = readings.order_by('measured_at')[:200]

        context['chart_labels'] = [r.measured_at.strftime('%d.%m %H:%M') for r in readings]
        context['chart_data'] = [r.value for r in readings]
        context['trips'] = Trip.objects.filter(vehicle=vehicle).order_by('-started_at')[:5]

    if request.htmx:
        return render(request, 'web/partials/chart.html', context)

    return render(request, 'web/client_detail.html', context)