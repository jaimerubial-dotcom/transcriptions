"""
Módulo para generar datos mock para todos los servicios de ConnectAPI
"""

import random
import secrets
import time
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from pathlib import Path
import hashlib


# ============================================================================
# Mock Data Generators
# ============================================================================

def generate_mock_users(count: int = 50) -> List[Dict]:
    """Genera usuarios mock para User Administration y User Data Discovery"""
    users = []
    domains = ['bank.com', 'finance.com', 'support.com']
    roles = ['Agent', 'Supervisor', 'Manager', 'Admin']
    
    for i in range(count):
        user_id = f"user_{10000 + i}"
        os_login = f"agent{1000 + i}"
        domain = random.choice(domains)
        
        users.append({
            'userId': user_id,
            'osLogin': os_login,
            'userName': f"User {os_login}",
            'email': f"{os_login}@{domain}",
            'domain': domain,
            'role': random.choice(roles),
            'status': random.choice(['Active', 'Inactive', 'Suspended']),
            'createdAt': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
            'lastLogin': (datetime.now() - timedelta(days=random.randint(0, 30))).isoformat() if random.random() > 0.3 else None
        })
    
    return users


def generate_mock_groups(count: int = 10) -> List[Dict]:
    """Genera grupos mock para User Administration"""
    groups = []
    group_types = ['Sales', 'Support', 'Compliance', 'Management', 'Technical']
    
    for i in range(count):
        group_id = f"group_{1000 + i}"
        group_type = random.choice(group_types)
        
        groups.append({
            'groupId': group_id,
            'groupName': f"{group_type} Team {i+1}",
            'groupType': group_type,
            'description': f"{group_type} department group",
            'memberCount': random.randint(5, 50),
            'createdAt': (datetime.now() - timedelta(days=random.randint(30, 365))).isoformat()
        })
    
    return groups


def generate_mock_profiles(count: int = 20) -> List[Dict]:
    """Genera perfiles mock para User Administration"""
    profiles = []
    profile_types = ['Standard', 'Premium', 'Admin', 'ReadOnly', 'Custom']
    
    for i in range(count):
        profile_id = f"profile_{100 + i}"
        
        profiles.append({
            'profileId': profile_id,
            'profileName': f"{random.choice(profile_types)} Profile {i+1}",
            'profileType': random.choice(profile_types),
            'permissions': generate_mock_permissions(),
            'createdAt': (datetime.now() - timedelta(days=random.randint(1, 180))).isoformat()
        })
    
    return profiles


def generate_mock_permissions() -> List[str]:
    """Genera permisos mock"""
    all_permissions = [
        'ViewCalls', 'ViewRecordings', 'ViewTranscripts', 'DownloadRecordings',
        'StartRecording', 'StopRecording', 'ManageUsers', 'ManageGroups',
        'ViewReports', 'ExportData', 'ManageSettings'
    ]
    return random.sample(all_permissions, k=random.randint(3, len(all_permissions)))


def generate_mock_login_tokens(count: int = 20) -> List[Dict]:
    """Genera tokens de login mock para Login Service"""
    tokens = []
    
    for i in range(count):
        token = secrets.token_urlsafe(32)
        user_id = f"user_{10000 + random.randint(0, 49)}"
        
        tokens.append({
            'loginToken': token,
            'userId': user_id,
            'sessionId': f"session_{secrets.token_hex(16)}",
            'expiresAt': (datetime.now() + timedelta(hours=8)).isoformat(),
            'createdAt': datetime.now().isoformat(),
            'isActive': True
        })
    
    return tokens


def generate_mock_recordings(count: int = 30) -> List[Dict]:
    """Genera grabaciones mock para Recording Control Service"""
    recordings = []
    statuses = ['Recording', 'Paused', 'Stopped', 'Completed', 'Failed']
    
    for i in range(count):
        recording_id = f"recording_{secrets.token_hex(8)}"
        call_id = f"call_{secrets.token_hex(8)}"
        
        recordings.append({
            'recordingId': recording_id,
            'callId': call_id,
            'status': random.choice(statuses),
            'startTime': (datetime.now() - timedelta(minutes=random.randint(1, 120))).isoformat(),
            'duration': random.randint(60, 3600),
            'filePath': f"/recordings/{recording_id}.wav",
            'fileSize': random.randint(1000000, 50000000),  # 1MB - 50MB
            'format': random.choice(['WAV', 'MP3', 'MP4']),
            'quality': random.choice(['Low', 'Medium', 'High'])
        })
    
    return recordings


def generate_mock_compliance_recordings(count: int = 15) -> List[Dict]:
    """Genera grabaciones de compliance mock"""
    recordings = []
    compliance_types = ['Regulatory', 'Legal', 'Quality', 'Training']
    
    for i in range(count):
        recording_id = f"compliance_{secrets.token_hex(8)}"
        
        recordings.append({
            'recordingId': recording_id,
            'complianceType': random.choice(compliance_types),
            'status': random.choice(['Active', 'Archived', 'Deleted']),
            'retentionPeriod': random.randint(30, 2555),  # 30 días - 7 años
            'createdAt': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
            'expiresAt': (datetime.now() + timedelta(days=random.randint(30, 2555))).isoformat()
        })
    
    return recordings


def generate_mock_playback_sessions(count: int = 25) -> List[Dict]:
    """Genera sesiones de reproducción mock para Playback Service"""
    sessions = []
    
    for i in range(count):
        session_id = f"playback_{secrets.token_hex(8)}"
        call_id = f"call_{secrets.token_hex(8)}"
        
        sessions.append({
            'sessionId': session_id,
            'callId': call_id,
            'status': random.choice(['Playing', 'Paused', 'Stopped', 'Completed']),
            'currentPosition': random.randint(0, 3600),
            'totalDuration': random.randint(60, 3600),
            'startTime': (datetime.now() - timedelta(minutes=random.randint(1, 60))).isoformat(),
            'userId': f"user_{10000 + random.randint(0, 49)}"
        })
    
    return sessions


def generate_mock_archives(count: int = 20) -> List[Dict]:
    """Genera archivos archivados mock para Archiving Service"""
    archives = []
    archive_types = ['Call', 'Recording', 'Transcript', 'Report']
    
    for i in range(count):
        archive_id = f"archive_{secrets.token_hex(8)}"
        
        archives.append({
            'archiveId': archive_id,
            'archiveType': random.choice(archive_types),
            'status': random.choice(['Archived', 'Restoring', 'Restored', 'Deleted']),
            'size': random.randint(1000000, 100000000),  # 1MB - 100MB
            'archivedAt': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat(),
            'storageLocation': f"/archive/{archive_id}",
            'compressionRatio': round(random.uniform(0.3, 0.8), 2)
        })
    
    return archives


def generate_mock_events(count: int = 100) -> List[Dict]:
    """Genera eventos mock para Events Service"""
    events = []
    event_types = [
        'CallStarted', 'CallEnded', 'RecordingStarted', 'RecordingStopped',
        'UserLogin', 'UserLogout', 'ArchiveCreated', 'ArchiveDeleted',
        'ComplianceAlert', 'SystemError', 'ConfigurationChanged'
    ]
    severities = ['Info', 'Warning', 'Error', 'Critical']
    
    for i in range(count):
        event_id = f"event_{secrets.token_hex(8)}"
        
        events.append({
            'eventId': event_id,
            'eventType': random.choice(event_types),
            'severity': random.choice(severities),
            'timestamp': (datetime.now() - timedelta(minutes=random.randint(0, 1440))).isoformat(),
            'source': random.choice(['System', 'User', 'Service', 'External']),
            'message': f"Mock event {i+1}",
            'userId': f"user_{10000 + random.randint(0, 49)}" if random.random() > 0.5 else None,
            'details': {'mock': True, 'index': i}
        })
    
    return sorted(events, key=lambda x: x['timestamp'], reverse=True)


# ============================================================================
# Mock Data Storage
# ============================================================================

class MockDataStore:
    """Almacén centralizado de datos mock"""
    
    def __init__(self):
        self.users = generate_mock_users()
        self.groups = generate_mock_groups()
        self.profiles = generate_mock_profiles()
        self.login_tokens = generate_mock_login_tokens()
        self.recordings = generate_mock_recordings()
        self.compliance_recordings = generate_mock_compliance_recordings()
        self.playback_sessions = generate_mock_playback_sessions()
        self.archives = generate_mock_archives()
        self.events = generate_mock_events()
        
        # Índices para búsqueda rápida
        self._build_indexes()
    
    def _build_indexes(self):
        """Construye índices para búsqueda rápida"""
        self.users_by_id = {u['userId']: u for u in self.users}
        self.users_by_os_login = {u['osLogin']: u for u in self.users}
        self.groups_by_id = {g['groupId']: g for g in self.groups}
        self.profiles_by_id = {p['profileId']: p for p in self.profiles}
        self.recordings_by_id = {r['recordingId']: r for r in self.recordings}
        self.recordings_by_call_id = {}
        for r in self.recordings:
            call_id = r.get('callId')
            if call_id:
                if call_id not in self.recordings_by_call_id:
                    self.recordings_by_call_id[call_id] = []
                self.recordings_by_call_id[call_id].append(r)
    
    def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """Obtiene un usuario por ID"""
        return self.users_by_id.get(user_id)
    
    def get_user_by_os_login(self, os_login: str) -> Optional[Dict]:
        """Obtiene un usuario por OS Login"""
        return self.users_by_os_login.get(os_login)
    
    def get_group_by_id(self, group_id: str) -> Optional[Dict]:
        """Obtiene un grupo por ID"""
        return self.groups_by_id.get(group_id)
    
    def get_profile_by_id(self, profile_id: str) -> Optional[Dict]:
        """Obtiene un perfil por ID"""
        return self.profiles_by_id.get(profile_id)
    
    def get_recording_by_id(self, recording_id: str) -> Optional[Dict]:
        """Obtiene una grabación por ID"""
        return self.recordings_by_id.get(recording_id)
    
    def get_recordings_by_call_id(self, call_id: str) -> List[Dict]:
        """Obtiene grabaciones por Call ID"""
        return self.recordings_by_call_id.get(call_id, [])
    
    def get_events_by_type(self, event_type: str, limit: Optional[int] = None) -> List[Dict]:
        """Obtiene eventos por tipo"""
        filtered = [e for e in self.events if e['eventType'] == event_type]
        if limit:
            return filtered[:limit]
        return filtered
    
    def get_events_by_severity(self, severity: str, limit: Optional[int] = None) -> List[Dict]:
        """Obtiene eventos por severidad"""
        filtered = [e for e in self.events if e['severity'] == severity]
        if limit:
            return filtered[:limit]
        return filtered


# Instancia global del almacén de datos mock
_mock_data_store = None


def load_mock_data_from_files(base_path: Path) -> Dict:
    """
    Carga datos mock desde archivos JSON organizados por funcionalidad
    """
    mock_data_dir = base_path / 'mock_data'
    data = {}
    
    if not mock_data_dir.exists():
        return data
    
    # Mapeo de archivos a funciones de carga
    file_mappings = {
        'login/tokens.json': 'login_tokens',
        'user_administration/users.json': 'users',
        'user_administration/groups.json': 'groups',
        'user_administration/profiles.json': 'profiles',
        'recording_control/recordings.json': 'recordings',
        'compliance_recording/compliance_recordings.json': 'compliance_recordings',
        'playback/playback_sessions.json': 'playback_sessions',
        'archiving/archives.json': 'archives',
        'events/events.json': 'events'
    }
    
    for file_path, key in file_mappings.items():
        full_path = mock_data_dir / file_path
        if full_path.exists():
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    data[key] = json.load(f)
            except Exception as e:
                print(f"Warning: No se pudo cargar {file_path}: {e}")
                data[key] = []
        else:
            data[key] = []
    
    return data


def get_mock_data_store(base_path: Optional[Path] = None) -> MockDataStore:
    """
    Obtiene la instancia global del almacén de datos mock
    Intenta cargar desde archivos, si no existen, genera datos nuevos
    """
    global _mock_data_store
    
    if _mock_data_store is None:
        if base_path is None:
            # Intentar obtener desde el contexto de la aplicación
            base_path = Path(__file__).parent.parent
        
        # Intentar cargar desde archivos
        file_data = load_mock_data_from_files(base_path)
        
        # Si hay datos en archivos, usarlos; si no, generar nuevos
        if file_data:
            store = MockDataStore()
            store.users = file_data.get('users', generate_mock_users())
            store.groups = file_data.get('groups', generate_mock_groups())
            store.profiles = file_data.get('profiles', generate_mock_profiles())
            store.login_tokens = file_data.get('login_tokens', generate_mock_login_tokens())
            store.recordings = file_data.get('recordings', generate_mock_recordings())
            store.compliance_recordings = file_data.get('compliance_recordings', generate_mock_compliance_recordings())
            store.playback_sessions = file_data.get('playback_sessions', generate_mock_playback_sessions())
            store.archives = file_data.get('archives', generate_mock_archives())
            store.events = file_data.get('events', generate_mock_events())
            store._build_indexes()
            _mock_data_store = store
        else:
            # Generar datos nuevos si no hay archivos
            _mock_data_store = MockDataStore()
    
    return _mock_data_store

