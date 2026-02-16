from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('simulate/', views.simulate_client, name='simulate_client'),
    path('alerts/', views.alerts_view, name='alerts'),
    path('logs/', views.logs_view, name='logs'),
    path('logs/<int:event_id>/', views.event_detail, name='event_detail'),
    path('logs/<int:event_id>/verify/', views.mark_event_verified, name='mark_event_verified'),
    path('api/nin/verify/', views.api_nin_verify, name='api_nin_verify'),
]
