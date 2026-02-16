import hashlib
import httpagentparser
import time  # NEW
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required, user_passes_test  # UPDATED
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.utils import timezone
from .models import Citizen, AccessEvent, Alert, SystemMetric  # UPDATED



def in_group(group_name):
    def check(u):
        return u.is_authenticated and u.groups.filter(name=group_name).exists()
    return user_passes_test(check, login_url='login')




def hash_nin(raw_nin):
    return hashlib.sha256(raw_nin.encode('utf-8')).hexdigest()




def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        return render(request, 'core/login.html', {'error': 'Invalid credentials'})
    return render(request, 'core/login.html')




def logout_view(request):
    logout(request)
    return redirect('login')




# Dashboard - ALL logged-in users can see this
@login_required
def dashboard(request):
    events = AccessEvent.objects.order_by('-timestamp')[:10]
    alerts = Alert.objects.order_by('-created_at')[:5]
    total_events = AccessEvent.objects.count()
    total_alerts = Alert.objects.count()



    # NEW: latest metrics for display (optional)
    latest_accuracy = SystemMetric.objects.filter(
        metric_type='train_accuracy'
    ).first()
    latest_latency = SystemMetric.objects.filter(
        metric_type='api_latency_ms'
    ).first()



    return render(request, 'core/dashboard.html', {
        'events': events,
        'alerts': alerts,
        'total_events': total_events,
        'total_alerts': total_alerts,
        'latest_accuracy': latest_accuracy,
        'latest_latency': latest_latency,
    })




# Agency operators AND NIMC admins can use the virtual client
@login_required
def simulate_client(request):
    if not (request.user.groups.filter(name='Agency_Operator').exists() or 
            request.user.groups.filter(name='NIMC_Admin').exists()):
        return redirect('login')
    return render(request, 'core/simulate_client.html')




# NIMC admins review all alerts
@in_group("NIMC_Admin")
def alerts_view(request):
    alerts = Alert.objects.select_related('event').order_by('-created_at')
    return render(request, 'core/alerts.html', {'alerts': alerts})




# Auditors AND NIMC admins see detailed logs
@login_required
def logs_view(request):
    if not (request.user.groups.filter(name='Auditor').exists() or 
            request.user.groups.filter(name='NIMC_Admin').exists()):
        return redirect('login')
    events = AccessEvent.objects.order_by('-timestamp')[:100]
    return render(request, 'core/logs.html', {'events': events})




@csrf_exempt
def api_nin_verify(request):
    start_time = time.perf_counter()  # NEW: for latency metric



    if request.method != 'POST':
        return JsonResponse({'detail': 'Method not allowed'}, status=405)



    nin = request.POST.get('nin', '')
    agency = request.POST.get('agency', 'Unknown Agency')
    role = request.POST.get('role', 'Unknown Role')



    client_ip = request.META.get('REMOTE_ADDR')
    user_agent = request.META.get('HTTP_USER_AGENT', '')



    os_name, browser_name = httpagentparser.simple_detect(user_agent) or ('Unknown OS', 'Unknown Browser')
    device_info = f"{browser_name} on {os_name}"



    nin_hash = hash_nin(nin)
    citizen = Citizen.objects.filter(nin_hash=nin_hash).first()
    success = citizen is not None



    # NEW: chain-of-custody hashes
    last_event = AccessEvent.objects.order_by('-timestamp').first()
    last_hash = last_event.chain_entry_hash if last_event else None



    payload = f"{nin_hash}|{agency}|{role}|{client_ip}|{timezone.now().isoformat()}"
    base_hash = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    if last_hash:
        entry_hash = hashlib.sha256(f"{last_hash}|{base_hash}".encode('utf-8')).hexdigest()
    else:
        entry_hash = base_hash



    event = AccessEvent.objects.create(
        user=request.user if request.user.is_authenticated else None,
        agency=agency,
        role=role,
        client_ip=client_ip,
        device_info=device_info,
        action='VERIFY',
        nin_hash=nin_hash,
        success=success,
        anomaly_score=0.0,
        label='COMPLIANT',
        created_by_system='web-api',         # NEW
        chain_prev_hash=last_hash,          # NEW
        chain_entry_hash=entry_hash,        # NEW
    )



    if not success:
        event.anomaly_score = 1.0
        event.label = 'SUSPICIOUS'
        event.save()
        Alert.objects.create(
            event=event,
            severity='MEDIUM',
            reason='Verification attempt for unknown NIN',
        )



    # NEW: store API latency metric
    duration_ms = (time.perf_counter() - start_time) * 1000.0
    SystemMetric.objects.create(
        metric_type='api_latency_ms',
        value=duration_ms,
        meta={
            'endpoint': 'api_nin_verify',
            'success': bool(success),
            'agency': agency,
        }
    )



    return JsonResponse({
        'success': success,
        'timestamp': timezone.now().isoformat(),
        'label': event.label,
        'anomaly_score': event.anomaly_score,
    })



# Auditors AND NIMC admins can inspect a single event in detail
@login_required
def event_detail(request, event_id):
    if not (request.user.groups.filter(name='Auditor').exists() or 
            request.user.groups.filter(name='NIMC_Admin').exists()):
        return redirect('login')
    event = get_object_or_404(AccessEvent, id=event_id)
    return render(request, 'core/event_detail.html', {'event': event})




# NIMC admin OR Auditor can mark an event as verified/compliant
@login_required
def mark_event_verified(request, event_id):
    # Check if user is in allowed groups
    if not (request.user.groups.filter(name='NIMC_Admin').exists() or 
            request.user.groups.filter(name='Auditor').exists()):
        return redirect('login')
    
    event = get_object_or_404(AccessEvent, id=event_id)
    event.action = 'VERIFIED'
    if event.label == 'SUSPICIOUS':
        event.label = 'COMPLIANT'
    event.save()
    return redirect('event_detail', event_id=event.id)
