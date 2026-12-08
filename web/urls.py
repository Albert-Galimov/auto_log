from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_view, name='landing'),
    path('dashboard/', views.dashboard_view, name='web-dashboard'),
    path('client/<int:client_id>/', views.client_detail_view, name='web-client-detail'),
]