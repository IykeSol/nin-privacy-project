from django.contrib import admin
from .models import Citizen, AccessEvent, Alert

@admin.register(Citizen)
class CitizenAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'nin_hash', 'age', 'gender', 'created_at')
    search_fields = ('full_name', 'nin_hash')

@admin.register(AccessEvent)
class AccessEventAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'agency', 'role', 'action', 'nin_hash', 'success', 'anomaly_score', 'label')
    list_filter = ('agency', 'role', 'action', 'label', 'success')
    search_fields = ('nin_hash', 'agency', 'role')

@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ('event', 'severity', 'reason', 'created_at')
    list_filter = ('severity',)
