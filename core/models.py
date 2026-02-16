from django.db import models
from django.contrib.auth.models import User


class Citizen(models.Model):
    nin_hash = models.CharField(max_length=128, unique=True)
    full_name = models.CharField(max_length=150)
    age = models.IntegerField()
    gender = models.CharField(max_length=10)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} ({self.nin_hash[:8]}...)"


class AccessEvent(models.Model):
    ACTION_CHOICES = [
        ('VERIFY', 'Verify NIN'),
        ('VIEW', 'View Details'),
    ]
    LABEL_CHOICES = [
        ('COMPLIANT', 'Compliant'),
        ('SUSPICIOUS', 'Suspicious'),
    ]

    timestamp = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    agency = models.CharField(max_length=100)
    role = models.CharField(max_length=100)
    client_ip = models.GenericIPAddressField(null=True, blank=True)
    device_info = models.CharField(max_length=200, blank=True)
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    nin_hash = models.CharField(max_length=128)
    success = models.BooleanField(default=True)
    anomaly_score = models.FloatField(default=0.0)
    label = models.CharField(max_length=20, choices=LABEL_CHOICES, default='COMPLIANT')

    # NEW forensic / provenance fields
    created_by_system = models.CharField(max_length=64, default='web-app')
    chain_prev_hash = models.CharField(max_length=128, blank=True, null=True)
    chain_entry_hash = models.CharField(max_length=128, blank=True, null=True)

    def __str__(self):
        return f"{self.agency} - {self.action} - {self.timestamp}"


class Alert(models.Model):
    event = models.OneToOneField(AccessEvent, on_delete=models.CASCADE, related_name='alert')
    created_at = models.DateTimeField(auto_now_add=True)
    severity = models.CharField(max_length=20, default='HIGH')
    reason = models.CharField(max_length=255)

    def __str__(self):
        return f"Alert {self.id} - {self.reason}"


class SystemMetric(models.Model):
    timestamp = models.DateTimeField(auto_now_add=True)
    metric_type = models.CharField(max_length=64)  # e.g. 'api_latency_ms', 'train_accuracy'
    value = models.FloatField()
    meta = models.JSONField(blank=True, null=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.metric_type}={self.value} @ {self.timestamp}"
