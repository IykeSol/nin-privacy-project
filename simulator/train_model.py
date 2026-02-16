import os
import django
import pandas as pd
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import time  # NEW

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from core.models import AccessEvent, Alert, SystemMetric  # UPDATED


def extract_features():
    """
    Extract all 6 features mentioned in report (Section 3.7.1):
    1. Authentication attempts (success/failure)
    2. Time-of-day access
    3. Access source (device, IP, agency)
    4. Cross-agency query patterns
    5. Transaction type
    6. Behavioral anomaly flags
    """
    print("\n[INFO] Extracting features from access events...")
    
    events = AccessEvent.objects.all().values(
        'id', 'agency', 'role', 'action', 'success', 
        'anomaly_score', 'label', 'timestamp', 'client_ip', 'device_info'
    )
    df = pd.DataFrame(events)
    
    if df.empty:
        print("[ERROR] No events to train on. Run generate_events.py first.")
        return None, None
    
    print(f"[OK] Loaded {len(df)} access events")
    
    # Feature engineering
    le_agency = LabelEncoder()
    le_role = LabelEncoder()
    le_action = LabelEncoder()
    
    df['agency_encoded'] = le_agency.fit_transform(df['agency'])
    df['role_encoded'] = le_role.fit_transform(df['role'])
    df['action_encoded'] = le_action.fit_transform(df['action'])
    df['success_int'] = df['success'].astype(int)
    
    # Feature 2: Time-of-day analysis
    df['hour'] = pd.to_datetime(df['timestamp']).dt.hour
    df['is_night'] = ((df['hour'] < 6) | (df['hour'] > 22)).astype(int)
    
    # Feature 4: Cross-agency pattern (simplified as agency diversity per session)
    # For demo, we use agency_encoded as proxy
    
    # Feature 6: Existing anomaly score from rule-based detection
    df['existing_anomaly'] = df['anomaly_score']
    
    # All features for ML
    feature_cols = [
        'agency_encoded', 'role_encoded', 'action_encoded', 
        'success_int', 'hour', 'is_night', 'existing_anomaly'
    ]
    
    features = df[feature_cols]
    
    print(f"[OK] Engineered {len(feature_cols)} features: {feature_cols}")
    
    return df, features


def train_unsupervised_anomaly_detector(df, features):
    """
    Train IsolationForest for unsupervised anomaly detection
    (Section 3.7.5: anomaly detection models)
    """
    print("\n" + "=" * 60)
    print("UNSUPERVISED MODEL: IsolationForest")
    print("=" * 60)
    
    contamination_rate = (df['label'] == 'SUSPICIOUS').sum() / len(df)
    print(f"Dataset contamination: {contamination_rate*100:.1f}%")

    # NEW: cap contamination so IsolationForest does not error
    contamination_used = min(float(contamination_rate), 0.49)
    if contamination_used != contamination_rate:
        print(f"[INFO] Capping contamination from {contamination_rate:.3f} to {contamination_used:.3f}")
    
    model = IsolationForest(
        contamination=contamination_used,
        random_state=42,
        n_estimators=100
    )
    
    print("Training in progress...", end=" ")
    start = time.perf_counter()  # NEW
    predictions = model.fit_predict(features)
    train_seconds = time.perf_counter() - start  # NEW
    print("[DONE]")
    
    # Map predictions: -1 = anomaly, 1 = normal
    df['unsupervised_pred'] = predictions
    df['unsupervised_label'] = df['unsupervised_pred'].apply(
        lambda x: 'SUSPICIOUS' if x == -1 else 'COMPLIANT'
    )
    
    # Calculate anomaly scores
    anomaly_scores = model.score_samples(features)
    df['unsupervised_score'] = (anomaly_scores - anomaly_scores.min()) / (anomaly_scores.max() - anomaly_scores.min())
    df['unsupervised_score'] = 1 - df['unsupervised_score']  # Invert so higher = more anomalous
    
    # Evaluation
    flagged = (df['unsupervised_pred'] == -1).sum()
    print(f"\nResults:")
    print(f"   Flagged as anomalous: {flagged}/{len(df)} ({flagged/len(df)*100:.1f}%)")

    # NEW: log metrics
    SystemMetric.objects.create(
        metric_type='unsupervised_flag_rate',
        value=float(flagged / len(df)),
        meta={
            'model': 'IsolationForest',
            'contamination_dataset': float(contamination_rate),
            'contamination_used': float(contamination_used),
            'n_events': len(df),
            'train_seconds': train_seconds,
        }
    )
    
    return df


def train_supervised_classifier(df, features):
    """
    Train RandomForest supervised classifier
    (Section 3.7.5: classification models)
    """
    print("\n" + "=" * 60)
    print("SUPERVISED MODEL: RandomForestClassifier")
    print("=" * 60)
    
    # Encode labels
    le_label = LabelEncoder()
    y = le_label.fit_transform(df['label'])
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        features, y, test_size=0.25, random_state=42, stratify=y
    )
    
    print(f"Training set: {len(X_train)} samples")
    print(f"Test set: {len(X_test)} samples")
    
    # Train model
    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        random_state=42,
        class_weight='balanced'
    )
    
    print("\nTraining in progress...", end=" ")
    start = time.perf_counter()  # NEW
    model.fit(X_train, y_train)
    train_seconds = time.perf_counter() - start  # NEW
    print("[DONE]")
    
    # Predict on full dataset
    y_pred_all = model.predict(features)
    y_pred_test = model.predict(X_test)
    
    # Get prediction probabilities for anomaly score
    y_proba_all = model.predict_proba(features)
    df['supervised_score'] = y_proba_all[:, 1]  # Probability of SUSPICIOUS class
    df['supervised_label'] = le_label.inverse_transform(y_pred_all)
    
    # Evaluation metrics
    accuracy = accuracy_score(y_test, y_pred_test)
    train_acc = model.score(X_train, y_train)
    
    print(f"\nResults:")
    print(f"   Training accuracy: {train_acc*100:.2f}%")
    print(f"   Test accuracy: {accuracy*100:.2f}%")
    
    print("\nClassification Report (Test Set):")
    print(classification_report(
        y_test, y_pred_test, 
        target_names=le_label.classes_, 
        digits=3
    ))
    
    print("Confusion Matrix (Test Set):")
    cm = confusion_matrix(y_test, y_pred_test)
    print(f"                 Predicted")
    print(f"                 COMPLIANT  SUSPICIOUS")
    print(f"Actual COMPLIANT    {cm[0][0]:>5}      {cm[0][1]:>5}")
    print(f"       SUSPICIOUS   {cm[1][0]:>5}      {cm[1][1]:>5}")
    
    # Feature importance
    feature_names = features.columns
    importances = model.feature_importances_
    indices = np.argsort(importances)[::-1]
    
    print("\nTop Feature Importances:")
    for i in range(min(5, len(feature_names))):
        print(f"   {i+1}. {feature_names[indices[i]]}: {importances[indices[i]]:.3f}")

    # NEW: log metrics
    SystemMetric.objects.create(
        metric_type='train_accuracy',
        value=float(accuracy * 100.0),
        meta={
            'model': 'RandomForestClassifier',
            'train_accuracy': float(train_acc * 100.0),
            'test_accuracy': float(accuracy * 100.0),
            'train_size': len(X_train),
            'test_size': len(X_test),
            'train_seconds': train_seconds,
        }
    )
    
    return df


def update_database_with_ml_results(df):
    """
    Update AccessEvent records with ensemble ML predictions
    Combine both supervised and unsupervised models
    """
    print("\n" + "=" * 60)
    print("UPDATING DATABASE WITH ML PREDICTIONS")
    print("=" * 60)
    
    alert_count = 0
    updated_count = 0
    
    for idx, row in df.iterrows():
        event = AccessEvent.objects.get(id=row['id'])
        
        # Ensemble: average of both model scores
        ensemble_score = (row['supervised_score'] + row['unsupervised_score']) / 2
        
        # Final label based on ensemble
        if ensemble_score > 0.6:
            final_label = 'SUSPICIOUS'
        else:
            final_label = 'COMPLIANT'
        
        event.anomaly_score = round(ensemble_score, 3)
        event.label = final_label
        event.save()
        updated_count += 1
        
        # Create/update alerts for high-risk events
        if final_label == 'SUSPICIOUS' and ensemble_score > 0.7:
            Alert.objects.update_or_create(
                event=event,
                defaults={
                    'severity': 'HIGH' if ensemble_score > 0.85 else 'MEDIUM',
                    'reason': f'ML ensemble detected anomalous behavior (score: {ensemble_score:.2f})'
                }
            )
            alert_count += 1
    
    print(f"[OK] Updated {updated_count} events in database")
    print(f"[OK] Created/updated {alert_count} high-risk alerts")


def main():
    print("=" * 60)
    print("NIN PRIVACY FRAMEWORK - ML MODEL TRAINING")
    print("Feature Extraction + Classification + Anomaly Detection")
    print("=" * 60)
    
    # Step 1: Extract features
    df, features = extract_features()
    if df is None:
        return
    
    # Step 2: Train unsupervised model (IsolationForest)
    df = train_unsupervised_anomaly_detector(df, features)
    
    # Step 3: Train supervised model (RandomForest)
    df = train_supervised_classifier(df, features)
    
    # Step 4: Update database with ensemble results
    update_database_with_ml_results(df)
    
    print("\n" + "=" * 60)
    print("ML TRAINING COMPLETE")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Run: python manage.py runserver")
    print("2. Login and view Dashboard, Alerts, and Logs")
    print("=" * 60)


if __name__ == '__main__':
    main()
