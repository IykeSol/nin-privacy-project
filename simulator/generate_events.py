import os
import django
import random
import hashlib
from datetime import datetime, timedelta

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import Citizen, AccessEvent, Alert

def hash_nin(nin):
    return hashlib.sha256(nin.encode()).hexdigest()

def create_sample_citizens():
    """Create 30 synthetic citizens with realistic Nigerian names"""
    citizens = [
        {'nin': '12345678901', 'name': 'Chukwu Okafor', 'age': 32, 'gender': 'Male'},
        {'nin': '23456789012', 'name': 'Amina Bello', 'age': 28, 'gender': 'Female'},
        {'nin': '34567890123', 'name': 'Emeka Nwosu', 'age': 45, 'gender': 'Male'},
        {'nin': '45678901234', 'name': 'Fatima Ibrahim', 'age': 36, 'gender': 'Female'},
        {'nin': '56789012345', 'name': 'Oluwaseun Adeyemi', 'age': 29, 'gender': 'Male'},
        {'nin': '67890123456', 'name': 'Ngozi Eze', 'age': 41, 'gender': 'Female'},
        {'nin': '78901234567', 'name': 'Yusuf Mohammed', 'age': 38, 'gender': 'Male'},
        {'nin': '89012345678', 'name': 'Blessing Okonkwo', 'age': 25, 'gender': 'Female'},
        {'nin': '90123456789', 'name': 'Ibrahim Suleiman', 'age': 52, 'gender': 'Male'},
        {'nin': '11234567890', 'name': 'Chioma Udeh', 'age': 33, 'gender': 'Female'},
        {'nin': '22345678901', 'name': 'Ahmed Hassan', 'age': 44, 'gender': 'Male'},
        {'nin': '33456789012', 'name': 'Tolu Akinola', 'age': 27, 'gender': 'Female'},
        {'nin': '44567890123', 'name': 'Obinna Nnadi', 'age': 39, 'gender': 'Male'},
        {'nin': '55678901234', 'name': 'Kemi Adegoke', 'age': 31, 'gender': 'Female'},
        {'nin': '66789012345', 'name': 'Musa Garba', 'age': 48, 'gender': 'Male'},
        {'nin': '77890123456', 'name': 'Ifeoma Okeke', 'age': 26, 'gender': 'Female'},
        {'nin': '88901234567', 'name': 'Bashir Yusuf', 'age': 35, 'gender': 'Male'},
        {'nin': '99012345678', 'name': 'Patience Udo', 'age': 42, 'gender': 'Female'},
        {'nin': '10123456789', 'name': 'Chinedu Obi', 'age': 37, 'gender': 'Male'},
        {'nin': '21234567890', 'name': 'Hauwa Bello', 'age': 30, 'gender': 'Female'},
        {'nin': '32345678901', 'name': 'Samuel Okoro', 'age': 46, 'gender': 'Male'},
        {'nin': '43456789012', 'name': 'Zainab Abubakar', 'age': 28, 'gender': 'Female'},
        {'nin': '54567890123', 'name': 'Tunde Oladele', 'age': 34, 'gender': 'Male'},
        {'nin': '65678901234', 'name': 'Grace Nwafor', 'age': 40, 'gender': 'Female'},
        {'nin': '76789012345', 'name': 'Kabiru Abdullahi', 'age': 49, 'gender': 'Male'},
        {'nin': '87890123456', 'name': 'Funmi Ajayi', 'age': 32, 'gender': 'Female'},
        {'nin': '98901234567', 'name': 'Peter Chukwuma', 'age': 43, 'gender': 'Male'},
        {'nin': '19012345678', 'name': 'Aisha Musa', 'age': 29, 'gender': 'Female'},
        {'nin': '20123456789', 'name': 'Vincent Nnamdi', 'age': 36, 'gender': 'Male'},
        {'nin': '31234567890', 'name': 'Folake Adewale', 'age': 38, 'gender': 'Female'},
    ]
    
    created_count = 0
    for c in citizens:
        _, created = Citizen.objects.get_or_create(
            nin_hash=hash_nin(c['nin']),
            defaults={
                'full_name': c['name'],
                'age': c['age'],
                'gender': c['gender']
            }
        )
        if created:
            created_count += 1
    
    print(f"[OK] Created {created_count} new sample citizens (Total: {len(citizens)})")
    return [c['nin'] for c in citizens]

def generate_events(count=140):
    """
    Generate 140 synthetic access events with realistic noise and overlap
    Real-world data has ambiguous cases that aren't perfectly separable
    """
    agencies = ['NIMC', 'Telecommunications', 'Banking', 'Immigration', 'Tax Authority', 'Health Ministry']
    roles = ['Agent', 'Officer', 'Manager', 'Supervisor', 'Administrator']
    ips = [
        '192.168.1.10', '192.168.1.15', '10.0.0.5', '10.0.0.8', 
        '172.16.0.20', '172.16.0.25', '203.0.113.45', '198.51.100.12'
    ]
    devices = ['Android', 'iOS', 'Windows', 'Linux', 'macOS']
    
    valid_nins = [
        '12345678901', '23456789012', '34567890123', '45678901234', '56789012345',
        '67890123456', '78901234567', '89012345678', '90123456789', '11234567890',
        '22345678901', '33456789012', '44567890123', '55678901234', '66789012345',
        '77890123456', '88901234567', '99012345678', '10123456789', '21234567890',
        '32345678901', '43456789012', '54567890123', '65678901234', '76789012345',
        '87890123456', '98901234567', '19012345678', '20123456789', '31234567890'
    ]
    invalid_nins = ['99999999999', '88888888888', '77777777777', '00000000000']
    
    print(f"\n[INFO] Generating {count} synthetic access events with realistic noise...")
    
    sessions = []
    session_count = random.randint(40, 50)
    
    for _ in range(session_count):
        # 20% clearly suspicious, 70% clearly normal, 10% ambiguous
        behavior_type = random.choices(
            ['malicious', 'normal', 'ambiguous'], 
            weights=[0.20, 0.70, 0.10]
        )[0]
        
        if behavior_type == 'malicious':
            # Clearly suspicious patterns
            requests_per_session = random.randint(6, 12)
            hour_of_day = random.choice([1, 2, 3, 4, 22, 23])
            cross_agency = random.random() < 0.75
            nin_pool = invalid_nins + random.sample(valid_nins, 2)
            failed_ratio = random.uniform(0.6, 0.95)
            is_suspicious = True
            
        elif behavior_type == 'ambiguous':
            # Edge cases - could be legitimate or suspicious
            requests_per_session = random.randint(3, 5)
            hour_of_day = random.choice([7, 19, 20, 21])  # Early morning or late evening
            cross_agency = random.random() < 0.4
            nin_pool = valid_nins
            failed_ratio = random.uniform(0.2, 0.5)  # Some failures but not extreme
            is_suspicious = random.choice([True, False])  # Randomly label these
            
        else:  # normal
            # Clearly legitimate patterns
            requests_per_session = random.randint(1, 3)
            hour_of_day = random.randint(8, 17)
            cross_agency = random.random() < 0.15
            nin_pool = valid_nins
            failed_ratio = random.uniform(0.0, 0.15)
            is_suspicious = False
        
        sessions.append({
            'requests': requests_per_session,
            'hour': hour_of_day,
            'cross_agency': cross_agency,
            'nin_pool': nin_pool,
            'failed_ratio': failed_ratio,
            'is_suspicious': is_suspicious,
            'behavior_type': behavior_type
        })
    
    event_count = 0
    suspicious_count = 0
    
    for session in sessions:
        base_agency = random.choice(agencies)
        base_ip = random.choice(ips)
        base_device = random.choice(devices)
        base_role = random.choice(roles)
        
        for req_num in range(session['requests']):
            if event_count >= count:
                break
            
            current_agency = random.choice(agencies) if session['cross_agency'] else base_agency
            client_ip = base_ip
            device_info = base_device
            action = 'VERIFY'
            nin = random.choice(session['nin_pool'])
            success = random.random() > session['failed_ratio']
            
            # Add realistic noise to features
            if session['behavior_type'] == 'ambiguous':
                # Introduce uncertainty
                if random.random() < 0.3:
                    success = not success  # Flip some outcomes
                if random.random() < 0.2:
                    session['hour'] += random.choice([-1, 1])  # Slightly shift time
            
            # Calculate base anomaly score
            anomaly_score = 0.0
            if session['is_suspicious']:
                anomaly_score += 0.25 if session['requests'] > 5 else 0.0
                anomaly_score += 0.2 if session['hour'] < 6 or session['hour'] > 21 else 0.0
                anomaly_score += 0.15 if session['cross_agency'] else 0.0
                anomaly_score += 0.25 if not success else 0.0
                # Add noise
                anomaly_score = min(anomaly_score + random.uniform(-0.1, 0.15), 1.0)
                label = 'SUSPICIOUS'
                suspicious_count += 1
            else:
                anomaly_score = random.uniform(0.0, 0.35)
                # Some false positives
                if random.random() < 0.05:
                    anomaly_score = random.uniform(0.5, 0.7)
                label = 'COMPLIANT'
            
            event = AccessEvent.objects.create(
                agency=current_agency,
                role=base_role,
                client_ip=client_ip,
                device_info=device_info,
                action=action,
                nin_hash=hash_nin(nin),
                success=success,
                anomaly_score=round(max(0.0, anomaly_score), 3),
                label=label
            )
            
            if label == 'SUSPICIOUS' and anomaly_score > 0.7:
                Alert.objects.create(
                    event=event,
                    severity='HIGH' if anomaly_score > 0.85 else 'MEDIUM',
                    reason=f'Anomalous pattern detected: unusual access time, high request frequency, or failed authentication'
                )
            
            event_count += 1
        
        if event_count >= count:
            break
    
    print(f"[OK] Generated {event_count} events")
    print(f"  - Compliant events: {event_count - suspicious_count}")
    print(f"  - Suspicious events: {suspicious_count}")
    print(f"  - Contamination rate: {suspicious_count/event_count*100:.1f}%")

if __name__ == '__main__':
    print("=" * 60)
    print("NIN PRIVACY FRAMEWORK - SYNTHETIC DATA GENERATION")
    print("=" * 60)
    create_sample_citizens()
    generate_events(140)
    print("\n[OK] Data generation complete!")
    print("=" * 60)
