"""
Servidor Mock de ConnectAPI
Simula exactamente la API de ConnectAPI pero devuelve los audios generados
"""

import os
import json
import secrets
import time
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
from functools import wraps
import xml.etree.ElementTree as ET

from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import hashlib
from mock_data import get_mock_data_store

app = Flask(__name__)
CORS(app)

# Importar configuración central
try:
    import sys
    root_dir = Path(__file__).parent.parent.parent
    if str(root_dir) not in sys.path:
        sys.path.insert(0, str(root_dir))
    from config import get_config
    _config = get_config()
    BASE_DIR = _config.base_directory
    MOCK_DATA_DIR = _config.mock_data_directory
    AUDIOS_DIR = _config.audios_directory
    MOCK_CREDENTIALS = _config.mock_server_credentials.copy()
    MOCK_SERVER_HOST = _config.mock_server_host
    MOCK_SERVER_PORT = _config.mock_server_port
    _USE_CENTRAL_CONFIG = True
except ImportError:
    # Fallback a configuración local si no hay configuración central
    BASE_DIR = Path(__file__).parent.parent
    MOCK_DATA_DIR = BASE_DIR / "mock_data"
    AUDIOS_DIR = MOCK_DATA_DIR / "audios"
    MOCK_CREDENTIALS = {
        "test_client": "test_secret",
    }
    MOCK_SERVER_HOST = "0.0.0.0"
    MOCK_SERVER_PORT = 5000
    # Cargar credenciales desde archivo si existe
    CONFIG_FILE = Path(__file__).parent / "mock_config.json"
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, 'r') as f:
            config = json.load(f)
            MOCK_CREDENTIALS.update(config.get('credentials', {}))
            MOCK_SERVER_HOST = config.get('host', MOCK_SERVER_HOST)
            MOCK_SERVER_PORT = config.get('port', MOCK_SERVER_PORT)
    _USE_CENTRAL_CONFIG = False

MOCK_TOKENS = {}  # Almacena tokens válidos: {token: {expires_at, client_id}}

# Cache de datos mock de llamadas
MOCK_CALLS_CACHE = None

# Almacén de datos mock para todos los servicios
MOCK_DATA = None


def require_auth(f):
    """Decorador para requerir autenticación OAuth2"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header:
            return jsonify({'error': 'Unauthorized', 'message': 'Missing Authorization header'}), 401
        
        try:
            token_type, token = auth_header.split(' ', 1)
            if token_type.lower() != 'bearer':
                return jsonify({'error': 'Unauthorized', 'message': 'Invalid token type'}), 401
        except ValueError:
            return jsonify({'error': 'Unauthorized', 'message': 'Invalid Authorization header format'}), 401
        
        # Verificar token
        if token not in MOCK_TOKENS:
            return jsonify({'error': 'Unauthorized', 'message': 'Invalid or expired token'}), 401
        
        token_info = MOCK_TOKENS[token]
        if time.time() > token_info['expires_at']:
            # Token expirado, eliminarlo
            del MOCK_TOKENS[token]
            return jsonify({'error': 'Unauthorized', 'message': 'Token expired'}), 401
        
        return f(*args, **kwargs)
    return decorated_function


def load_audio_files() -> List[Dict]:
    """Carga información de todos los archivos de audio disponibles"""
    if not AUDIOS_DIR.exists():
        return []
    
    audio_files = []
    for audio_file in sorted(AUDIOS_DIR.glob("*.mp4")):
        if not audio_file.is_file():
            continue
        
        # Extraer información del nombre del archivo
        # Formato: {category}_{lang}_{number}_{title}.mp4
        name_parts = audio_file.stem.split('_', 3)
        if len(name_parts) >= 4:
            category, lang, number, title = name_parts
        else:
            category = "unknown"
            lang = "en"
            number = "01"
            title = audio_file.stem
        
        # Generar ID único basado en el hash del archivo
        file_hash = hashlib.md5(str(audio_file).encode()).hexdigest()[:12]
        call_id = f"call_{file_hash}"
        
        # Obtener información del archivo
        file_size = audio_file.stat().st_size
        modified_time = datetime.fromtimestamp(audio_file.stat().st_mtime)
        
        # Generar transcripción mock basada en el nombre del archivo
        transcript = generate_mock_transcript(category, lang, title)
        
        # Calcular duración en segundos
        duration_seconds = random.randint(60, 600)
        
        # Generar datos adicionales para simular campos del Call Discovery Service
        os_login = f"user_{random.randint(1000, 9999)}"
        user_id = f"uid_{random.randint(10000, 99999)}"
        external_call_id = f"ext_{file_hash[:8]}"
        
        audio_files.append({
            'id': call_id,
            'callId': call_id,
            'interactionId': call_id,
            'externalCallId': external_call_id,
            'title': title.replace('_', ' '),
            'category': category,
            'language': lang,
            'startTime': modified_time.isoformat(),
            'startDateTime': modified_time.isoformat(),
            'timestamp': modified_time.isoformat(),
            'duration': str(duration_seconds),  # Duración en segundos como string
            'durationSeconds': duration_seconds,  # Duración en segundos como número
            'direction': 'inbound' if 'support' in category or 'regulatory' in category else 'outbound',
            'status': 'completed',
            'filePath': str(audio_file),
            'fileName': audio_file.name,
            'fileSize': file_size,
            'fileSizeBytes': file_size,  # Tamaño en bytes
            'transcript': transcript,
            'hasRecording': True,
            'hasTranscript': True,
            'createdAt': modified_time.isoformat(),
            'updatedAt': modified_time.isoformat(),
            # Campos adicionales para Call Discovery Service
            'osLogin': os_login,
            'userId': user_id,
            'userName': f"User {os_login}",
            'completeId': f"complete_{file_hash[:10]}"
        })
    
    return audio_files


def generate_mock_transcript(category: str, lang: str, title: str) -> str:
    """Genera una transcripción mock basada en la categoría y título"""
    # Transcripciones básicas según categoría
    transcripts = {
        'onboarding': {
            'en': "Banker: Good morning, thank you for choosing our bank. How can I assist you today? Client: I'm interested in opening an account. Banker: Excellent! Let me gather some information from you.",
            'es': "Banquero: Buenos dias, bienvenido a nuestro banco. En que puedo ayudarle? Cliente: Estoy interesado en abrir una cuenta. Banquero: Excelente, dejeme recopilar algunos datos."
        },
        'transfers': {
            'en': "Agent: Thank you for calling. How can I help you? Client: I need to make a transfer. Agent: I can help you with that. What's the amount?",
            'es': "Agente: Gracias por llamar. Como puedo ayudarle? Cliente: Necesito hacer una transferencia. Agente: Con gusto le ayudo. Cual es el monto?"
        },
        'activity_report': {
            'en': "Banker: Good afternoon. I understand you'd like to discuss your portfolio? Client: Yes, I've been thinking about diversifying. Banker: That's a valid concern. Let me review your current situation.",
            'es': "Banquero: Buenas tardes. Entiendo que quiere revisar su portafolio. Cliente: Si, he estado pensando en diversificar. Banquero: Es una preocupacion valida. Dejeme revisar su situacion."
        },
        'app_support': {
            'en': "Support: Thank you for calling technical support. How can I help you? Client: I'm having trouble with the mobile app. Support: I understand. Let me help you resolve this.",
            'es': "Soporte: Gracias por llamar al soporte tecnico. Como puedo ayudarle? Cliente: Tengo problemas con la aplicacion movil. Soporte: Entiendo, le ayudo a resolverlo."
        },
        'regulatory': {
            'en': "Banker: Hello, this is the compliance department. We need to update some information for regulatory purposes. Client: What information do you need?",
            'es': "Banquero: Hola, departamento de cumplimiento. Necesitamos actualizar informacion por requisitos regulatorios. Cliente: Que informacion necesitan?"
        }
    }
    
    return transcripts.get(category, {}).get(lang, "Transcript not available")


def get_mock_calls() -> List[Dict]:
    """Obtiene la lista de llamadas mock (cache)"""
    global MOCK_CALLS_CACHE
    
    if MOCK_CALLS_CACHE is None:
        MOCK_CALLS_CACHE = load_audio_files()
    
    return MOCK_CALLS_CACHE


def get_mock_data() -> 'MockDataStore':
    """Obtiene el almacén de datos mock"""
    global MOCK_DATA
    
    if MOCK_DATA is None:
        MOCK_DATA = get_mock_data_store(BASE_DIR)
    
    return MOCK_DATA


# Endpoints de autenticación
@app.route('/oauth/token', methods=['POST'])
def oauth_token():
    """
    Endpoint OAuth2 para obtener token de acceso
    Implementa client_credentials flow
    """
    # Verificar Content-Type
    if request.content_type != 'application/x-www-form-urlencoded':
        return jsonify({'error': 'invalid_request', 'message': 'Content-Type must be application/x-www-form-urlencoded'}), 400
    
    grant_type = request.form.get('grant_type')
    client_id = request.form.get('client_id')
    client_secret = request.form.get('client_secret')
    
    if grant_type != 'client_credentials':
        return jsonify({'error': 'unsupported_grant_type', 'message': 'Only client_credentials grant type is supported'}), 400
    
    if not client_id or not client_secret:
        return jsonify({'error': 'invalid_request', 'message': 'client_id and client_secret are required'}), 400
    
    # Verificar credenciales
    if client_id not in MOCK_CREDENTIALS or MOCK_CREDENTIALS[client_id] != client_secret:
        return jsonify({'error': 'invalid_client', 'message': 'Invalid client credentials'}), 401
    
    # Generar token
    access_token = secrets.token_urlsafe(32)
    expires_in = 3600  # 1 hora
    
    MOCK_TOKENS[access_token] = {
        'client_id': client_id,
        'expires_at': time.time() + expires_in,
        'created_at': time.time()
    }
    
    return jsonify({
        'access_token': access_token,
        'token_type': 'Bearer',
        'expires_in': expires_in,
        'scope': 'read write'
    })


# Endpoints de API
@app.route('/v1/calls', methods=['GET'])
@require_auth
def get_calls():
    """
    Obtiene lista de llamadas con filtros de fecha
    Parámetros: startDate, endDate, limit, offset
    """
    calls = get_mock_calls()
    
    # Filtrar por fecha (solo si se especifican fechas)
    start_date_str = request.args.get('startDate')
    end_date_str = request.args.get('endDate')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
        except:
            start_date = None
    
    if end_date_str:
        try:
            end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
        except:
            end_date = None
    
    # Filtrar llamadas por fecha (solo si se especificaron fechas)
    filtered_calls = []
    for call in calls:
        # Si no se especificaron fechas, incluir todas las llamadas
        if not start_date_str and not end_date_str:
            filtered_calls.append(call)
        else:
            # Filtrar por fecha solo si se especificaron
            call_time = datetime.fromisoformat(call['startTime'].replace('Z', '+00:00'))
            if start_date and call_time < start_date:
                continue
            if end_date and call_time > end_date:
                continue
            filtered_calls.append(call)
    
    # Aplicar limit y offset
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    if limit:
        limit = int(limit)
        filtered_calls = filtered_calls[offset:offset + limit]
    else:
        filtered_calls = filtered_calls[offset:]
    
    # Calcular total antes de aplicar paginación
    total_before_pagination = len(filtered_calls)
    
    # Aplicar paginación
    if limit:
        paginated_calls = filtered_calls[offset:offset + limit]
    else:
        paginated_calls = filtered_calls[offset:]
    
    return jsonify({
        'data': paginated_calls,
        'total': total_before_pagination,
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_calls)
    })


@app.route('/v1/calls/<call_id>', methods=['GET'])
@require_auth
def get_call_by_id(call_id):
    """Obtiene detalles de una llamada específica (equivalente a GetCallInfo)"""
    calls = get_mock_calls()
    
    # Buscar llamada por ID
    call = next((c for c in calls if c['id'] == call_id or c['callId'] == call_id), None)
    
    if not call:
        return jsonify({'error': 'NotFound', 'message': f'Call {call_id} not found'}), 404
    
    # Retornar detalles completos
    call_details = {k: v for k, v in call.items() if k != 'transcript'}
    return jsonify(call_details)


@app.route('/v1/interactions/<interaction_id>', methods=['GET'])
@require_auth
def get_interaction_by_id(interaction_id):
    """Obtiene detalles de una interacción específica"""
    calls = get_mock_calls()
    
    # Buscar interacción por ID
    interaction = next((c for c in calls if c['id'] == interaction_id or c['interactionId'] == interaction_id or c['callId'] == interaction_id), None)
    
    if not interaction:
        return jsonify({'error': 'NotFound', 'message': f'Interaction {interaction_id} not found'}), 404
    
    # Retornar detalles completos
    interaction_details = {k: v for k, v in interaction.items() if k != 'transcript'}
    return jsonify(interaction_details)


@app.route('/v1/interactions/<interaction_id>/businessData', methods=['GET'])
@require_auth
def get_business_data_by_interaction_id(interaction_id):
    """
    Obtiene los business data de una interacción (equivalente a GetBusinessDataByInteractionId)
    
    NOTA: Según la documentación del API real, este endpoint devuelve:
    - Category: Categoría de la interacción
    - Title: Título de la interacción
    - InteractionId: ID de la interacción
    """
    calls = get_mock_calls()
    
    # Buscar interacción por ID
    interaction = next((c for c in calls if c['id'] == interaction_id or c['interactionId'] == interaction_id or c['callId'] == interaction_id), None)
    
    if not interaction:
        return jsonify({'error': 'NotFound', 'message': f'Interaction {interaction_id} not found'}), 404
    
    # Retornar business data según la estructura real del API
    # (basado en la implementación SOAP GetBusinessDataByInteractionId)
    business_data = {
        'Category': interaction.get('category', ''),
        'Title': interaction.get('title', ''),
        'InteractionId': interaction.get('interactionId') or interaction.get('id', '')
    }
    
    return jsonify(business_data)


@app.route('/v1/interactions/<interaction_id>/userInfo', methods=['GET'])
@require_auth
def get_user_info_by_interaction(interaction_id):
    """Obtiene información del usuario de una interacción (equivalente a GetUserInfoByInteraction)"""
    calls = get_mock_calls()
    
    # Buscar interacción por ID
    interaction = next((c for c in calls if c['id'] == interaction_id or c['interactionId'] == interaction_id or c['callId'] == interaction_id), None)
    
    if not interaction:
        return jsonify({'error': 'NotFound', 'message': f'Interaction {interaction_id} not found'}), 404
    
    # Retornar información de usuario (simulado)
    user_info = {
        'interactionId': interaction.get('interactionId') or interaction.get('id'),
        'osLogin': interaction.get('osLogin', 'mock_user'),
        'userId': interaction.get('userId', f"user_{interaction.get('id', 'unknown')}"),
        'userName': interaction.get('userName', 'Mock User'),
        'direction': interaction.get('direction')
    }
    
    return jsonify(user_info)


@app.route('/v1/interactions/<interaction_id>/completeId', methods=['GET'])
@require_auth
def get_complete_id_by_interaction_id(interaction_id):
    """Obtiene el Complete ID de una interacción (equivalente a GetCompleteIdByInteractionId)"""
    calls = get_mock_calls()
    
    # Buscar interacción por ID
    interaction = next((c for c in calls if c['id'] == interaction_id or c['interactionId'] == interaction_id or c['callId'] == interaction_id), None)
    
    if not interaction:
        return jsonify({'error': 'NotFound', 'message': f'Interaction {interaction_id} not found'}), 404
    
    # Retornar Complete ID
    return jsonify({
        'interactionId': interaction.get('interactionId') or interaction.get('id'),
        'completeId': interaction.get('completeId', f"complete_{interaction.get('id', 'unknown')}")
    })


@app.route('/v1/interactions/byComplete', methods=['GET'])
@require_auth
def get_interactions_by_complete():
    """
    Obtiene interacciones por Complete ID (equivalente a GetInteractionListByComplete)
    Parámetros: completeId (requerido), startDate, endDate, limit, offset
    """
    complete_id = request.args.get('completeId')
    if not complete_id:
        return jsonify({'error': 'BadRequest', 'message': 'completeId parameter is required'}), 400
    
    calls = get_mock_calls()
    
    # Filtrar por completeId
    filtered_interactions = []
    for interaction in calls:
        if interaction.get('completeId') == complete_id:
            # Filtrar por fecha si se proporciona
            start_date_str = request.args.get('startDate')
            end_date_str = request.args.get('endDate')
            
            if start_date_str or end_date_str:
                interaction_time = datetime.fromisoformat(interaction['startTime'].replace('Z', '+00:00'))
                if start_date_str:
                    try:
                        start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                        if interaction_time < start_date:
                            continue
                    except:
                        pass
                if end_date_str:
                    try:
                        end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                        if interaction_time > end_date:
                            continue
                    except:
                        pass
            
            filtered_interactions.append(interaction)
    
    # Aplicar limit y offset
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    total_before_pagination = len(filtered_interactions)
    
    if limit:
        limit = int(limit)
        paginated_interactions = filtered_interactions[offset:offset + limit]
    else:
        paginated_interactions = filtered_interactions[offset:]
    
    return jsonify({
        'data': paginated_interactions,
        'total': total_before_pagination,
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_interactions),
        'completeId': complete_id
    })


@app.route('/v1/interactions', methods=['GET'])
@require_auth
def get_interactions():
    """
    Obtiene lista de interacciones con filtros
    Parámetros: startDate, endDate, limit, offset, osLogin, externalCallId, businessData
    """
    calls = get_mock_calls()
    
    # Filtrar por fecha (solo si se especifican fechas)
    start_date_str = request.args.get('startDate')
    end_date_str = request.args.get('endDate')
    
    start_date = None
    end_date = None
    
    if start_date_str:
        try:
            start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
        except:
            start_date = None
    
    if end_date_str:
        try:
            end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
        except:
            end_date = None
    
    # Filtros adicionales del Call Discovery Service
    os_login = request.args.get('osLogin')
    external_call_id = request.args.get('externalCallId')
    business_data = request.args.get('businessData')
    
    # Filtrar interacciones
    filtered_interactions = []
    for interaction in calls:
        # Filtrar por osLogin
        if os_login and interaction.get('osLogin') != os_login:
            continue
        
        # Filtrar por externalCallId
        if external_call_id:
            # Buscar en el campo externalCallId del objeto
            interaction_external_id = interaction.get('externalCallId')
            if interaction_external_id != external_call_id:
                continue
        
        # Filtrar por businessData (simulado: buscar en category o title)
        if business_data and business_data.lower() not in interaction.get('category', '').lower() and business_data.lower() not in interaction.get('title', '').lower():
            continue
        
        # Filtrar por fecha (solo si se especificaron fechas)
        if start_date_str or end_date_str:
            interaction_time = datetime.fromisoformat(interaction['startTime'].replace('Z', '+00:00'))
            if start_date and interaction_time < start_date:
                continue
            if end_date and interaction_time > end_date:
                continue
        
        filtered_interactions.append(interaction)
    
    # Aplicar limit y offset
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    # Calcular total antes de aplicar paginación
    total_before_pagination = len(filtered_interactions)
    
    # Aplicar paginación
    if limit:
        limit = int(limit)
        paginated_interactions = filtered_interactions[offset:offset + limit]
    else:
        paginated_interactions = filtered_interactions[offset:]
    
    return jsonify({
        'data': paginated_interactions,
        'total': total_before_pagination,
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_interactions)
    })


@app.route('/v1/calls/search', methods=['GET'])
@require_auth
def search_calls():
    """Busca llamadas por texto en transcripciones"""
    query = request.args.get('q')
    if not query:
        return jsonify({'error': 'BadRequest', 'message': 'Query parameter "q" is required'}), 400
    
    calls = get_mock_calls()
    
    # Filtrar por fecha si se proporciona
    start_date_str = request.args.get('startDate')
    end_date_str = request.args.get('endDate')
    
    filtered_calls = []
    for call in calls:
        # Buscar en transcripción
        transcript = call.get('transcript', '').lower()
        if query.lower() in transcript or query.lower() in call.get('title', '').lower():
            # Verificar fecha si se proporciona
            if start_date_str or end_date_str:
                call_time = datetime.fromisoformat(call['startTime'].replace('Z', '+00:00'))
                if start_date_str:
                    start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
                    if call_time < start_date:
                        continue
                if end_date_str:
                    end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
                    if call_time > end_date:
                        continue
            
            filtered_calls.append(call)
    
    # Aplicar limit y offset
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    # Calcular total antes de aplicar paginación
    total_before_pagination = len(filtered_calls)
    
    # Aplicar paginación
    if limit:
        limit = int(limit)
        paginated_calls = filtered_calls[offset:offset + limit]
    else:
        paginated_calls = filtered_calls[offset:]
    
    return jsonify({
        'data': paginated_calls,
        'total': total_before_pagination,
        'query': query,
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_calls)
    })


# ============================================================================
# REST Endpoints - Login Service
# ============================================================================

@app.route('/v1/login', methods=['POST'])
def login():
    """
    Login endpoint (equivalente a ClientLogin)
    Body: { "username": "...", "password": "...", "domain": "..." (opcional) }
    NOTA: Este endpoint NO requiere autenticación OAuth, es el método para obtener credenciales
    """
    data = request.get_json() or {}
    username = data.get('username') or data.get('Username')
    password = data.get('password') or data.get('Password')
    domain = data.get('domain') or data.get('Domain')
    
    # En modo mock, aceptamos cualquier credencial válida
    # Si no se proporciona username, generamos un usuario mock
    mock_data = get_mock_data()
    
    if username:
        user = mock_data.get_user_by_os_login(username)
        if not user:
            # Si el usuario no existe, creamos uno temporal para el mock
            user = {
                'userId': f"uid_{secrets.token_hex(8)}",
                'osLogin': username,
                'userName': f"User {username}",
                'email': f"{username}@example.com",
                'role': 'User'
            }
    else:
        # Si no se proporciona username, generamos uno mock
        user = {
            'userId': f"uid_{secrets.token_hex(8)}",
            'osLogin': f"user_{secrets.token_hex(8)}",
            'userName': "Mock User",
            'email': "mock@example.com",
            'role': 'User'
        }
    
    # Generar token de login
    login_token = secrets.token_urlsafe(32)
    
    return jsonify({
        'loginToken': login_token,
        'userId': user['userId'],
        'sessionId': f"session_{secrets.token_hex(16)}",
        'expiresAt': (datetime.now() + timedelta(hours=8)).isoformat(),
        'user': {
            'userId': user['userId'],
            'osLogin': user['osLogin'],
            'userName': user['userName'],
            'email': user.get('email'),
            'role': user.get('role')
        }
    })


# ============================================================================
# REST Endpoints - User Administration Service
# ============================================================================

@app.route('/v1/users', methods=['GET'])
@require_auth
def get_users():
    """Obtiene lista de usuarios"""
    mock_data = get_mock_data()
    users = mock_data.users
    
    # Aplicar paginación
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    if limit:
        limit = int(limit)
        paginated_users = users[offset:offset + limit]
    else:
        paginated_users = users[offset:]
    
    return jsonify({
        'data': paginated_users,
        'total': len(users),
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_users)
    })


@app.route('/v1/users/<user_id>', methods=['GET'])
@require_auth
def get_user_by_id(user_id):
    """Obtiene un usuario por ID"""
    mock_data = get_mock_data()
    user = mock_data.get_user_by_id(user_id)
    
    if not user:
        return jsonify({'error': 'NotFound', 'message': f'User {user_id} not found'}), 404
    
    return jsonify(user)


@app.route('/v1/groups', methods=['GET'])
@require_auth
def get_groups():
    """Obtiene lista de grupos"""
    mock_data = get_mock_data()
    groups = mock_data.groups
    
    return jsonify({
        'data': groups,
        'total': len(groups),
        'count': len(groups)
    })


@app.route('/v1/groups/<group_id>', methods=['GET'])
@require_auth
def get_group_by_id(group_id):
    """Obtiene un grupo por ID"""
    mock_data = get_mock_data()
    group = mock_data.get_group_by_id(group_id)
    
    if not group:
        return jsonify({'error': 'NotFound', 'message': f'Group {group_id} not found'}), 404
    
    return jsonify(group)


@app.route('/v1/profiles', methods=['GET'])
@require_auth
def get_profiles():
    """Obtiene lista de perfiles"""
    mock_data = get_mock_data()
    profiles = mock_data.profiles
    
    return jsonify({
        'data': profiles,
        'total': len(profiles),
        'count': len(profiles)
    })


@app.route('/v1/profiles/<profile_id>', methods=['GET'])
@require_auth
def get_profile_by_id(profile_id):
    """Obtiene un perfil por ID"""
    mock_data = get_mock_data()
    profile = mock_data.get_profile_by_id(profile_id)
    
    if not profile:
        return jsonify({'error': 'NotFound', 'message': f'Profile {profile_id} not found'}), 404
    
    return jsonify(profile)


# ============================================================================
# REST Endpoints - User Data Discovery Service
# ============================================================================

@app.route('/v1/users/<user_id>/info', methods=['GET'])
@require_auth
def get_user_info_by_user_id(user_id):
    """Obtiene información de usuario por User ID (equivalente a GetUserInfoByUserId)"""
    mock_data = get_mock_data()
    user = mock_data.get_user_by_id(user_id)
    
    if not user:
        return jsonify({'error': 'NotFound', 'message': f'User {user_id} not found'}), 404
    
    return jsonify(user)


# ============================================================================
# REST Endpoints - Recording Control Service
# ============================================================================

@app.route('/v1/recordings', methods=['GET'])
@require_auth
def get_recordings():
    """Obtiene lista de grabaciones"""
    mock_data = get_mock_data()
    recordings = mock_data.recordings
    
    # Filtrar por callId si se proporciona
    call_id = request.args.get('callId')
    if call_id:
        recordings = mock_data.get_recordings_by_call_id(call_id)
    
    # Aplicar paginación
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    if limit:
        limit = int(limit)
        paginated_recordings = recordings[offset:offset + limit]
    else:
        paginated_recordings = recordings[offset:]
    
    return jsonify({
        'data': paginated_recordings,
        'total': len(recordings),
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_recordings)
    })


@app.route('/v1/recordings/<recording_id>', methods=['GET'])
@require_auth
def get_recording_by_id(recording_id):
    """Obtiene una grabación por ID"""
    mock_data = get_mock_data()
    recording = mock_data.get_recording_by_id(recording_id)
    
    if not recording:
        return jsonify({'error': 'NotFound', 'message': f'Recording {recording_id} not found'}), 404
    
    return jsonify(recording)


@app.route('/v1/recordings/start', methods=['POST'])
@require_auth
def start_recording():
    """Inicia una grabación (equivalente a StartRodByOsLogin, StartRodByAgent, etc.)"""
    data = request.get_json() or {}
    os_login = data.get('osLogin') or data.get('os_login')
    agent_id = data.get('agentId') or data.get('agent_id')
    call_id = data.get('callId') or data.get('call_id')
    
    recording_id = f"recording_{secrets.token_hex(8)}"
    
    return jsonify({
        'recordingId': recording_id,
        'status': 'Recording',
        'startTime': datetime.now().isoformat(),
        'osLogin': os_login,
        'agentId': agent_id,
        'callId': call_id
    })


@app.route('/v1/recordings/<recording_id>/stop', methods=['POST'])
@require_auth
def stop_recording(recording_id):
    """Detiene una grabación"""
    return jsonify({
        'recordingId': recording_id,
        'status': 'Stopped',
        'stopTime': datetime.now().isoformat()
    })


# ============================================================================
# REST Endpoints - Compliance Recording Control Service
# ============================================================================

@app.route('/v1/compliance/recordings', methods=['GET'])
@require_auth
def get_compliance_recordings():
    """Obtiene lista de grabaciones de compliance"""
    mock_data = get_mock_data()
    recordings = mock_data.compliance_recordings
    
    # Filtrar por tipo si se proporciona
    compliance_type = request.args.get('type')
    if compliance_type:
        recordings = [r for r in recordings if r.get('complianceType') == compliance_type]
    
    return jsonify({
        'data': recordings,
        'total': len(recordings),
        'count': len(recordings)
    })


@app.route('/v1/compliance/recordings/<recording_id>', methods=['GET'])
@require_auth
def get_compliance_recording_by_id(recording_id):
    """Obtiene una grabación de compliance por ID"""
    mock_data = get_mock_data()
    recording = next((r for r in mock_data.compliance_recordings if r['recordingId'] == recording_id), None)
    
    if not recording:
        return jsonify({'error': 'NotFound', 'message': f'Compliance recording {recording_id} not found'}), 404
    
    return jsonify(recording)


# ============================================================================
# REST Endpoints - Playback Service
# ============================================================================

@app.route('/v1/playback/sessions', methods=['GET'])
@require_auth
def get_playback_sessions():
    """Obtiene lista de sesiones de reproducción"""
    mock_data = get_mock_data()
    sessions = mock_data.playback_sessions
    
    # Filtrar por callId si se proporciona
    call_id = request.args.get('callId')
    if call_id:
        sessions = [s for s in sessions if s.get('callId') == call_id]
    
    return jsonify({
        'data': sessions,
        'total': len(sessions),
        'count': len(sessions)
    })


@app.route('/v1/playback/sessions/<session_id>', methods=['GET'])
@require_auth
def get_playback_session_by_id(session_id):
    """Obtiene una sesión de reproducción por ID"""
    mock_data = get_mock_data()
    session = next((s for s in mock_data.playback_sessions if s['sessionId'] == session_id), None)
    
    if not session:
        return jsonify({'error': 'NotFound', 'message': f'Playback session {session_id} not found'}), 404
    
    return jsonify(session)


@app.route('/v1/playback/start', methods=['POST'])
@require_auth
def start_playback():
    """Inicia una sesión de reproducción"""
    data = request.get_json() or {}
    call_id = data.get('callId') or data.get('call_id')
    interaction_id = data.get('interactionId') or data.get('interaction_id')
    
    session_id = f"playback_{secrets.token_hex(8)}"
    
    return jsonify({
        'sessionId': session_id,
        'callId': call_id or interaction_id,
        'status': 'Playing',
        'startTime': datetime.now().isoformat(),
        'streamUrl': f"http://localhost:5000/v1/playback/stream/{session_id}"
    })


@app.route('/v1/playback/sessions/<session_id>/stop', methods=['POST'])
@require_auth
def stop_playback(session_id):
    """Detiene una sesión de reproducción"""
    return jsonify({
        'sessionId': session_id,
        'status': 'Stopped',
        'stopTime': datetime.now().isoformat()
    })


# ============================================================================
# REST Endpoints - Archiving Service
# ============================================================================

@app.route('/v1/archives', methods=['GET'])
@require_auth
def get_archives():
    """Obtiene lista de archivos archivados"""
    mock_data = get_mock_data()
    archives = mock_data.archives
    
    # Filtrar por tipo si se proporciona
    archive_type = request.args.get('type')
    if archive_type:
        archives = [a for a in archives if a.get('archiveType') == archive_type]
    
    # Aplicar paginación
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit')
    
    if limit:
        limit = int(limit)
        paginated_archives = archives[offset:offset + limit]
    else:
        paginated_archives = archives[offset:]
    
    return jsonify({
        'data': paginated_archives,
        'total': len(archives),
        'limit': int(limit) if limit else None,
        'offset': offset,
        'count': len(paginated_archives)
    })


@app.route('/v1/archives/<archive_id>', methods=['GET'])
@require_auth
def get_archive_by_id(archive_id):
    """Obtiene un archivo archivado por ID"""
    mock_data = get_mock_data()
    archive = next((a for a in mock_data.archives if a['archiveId'] == archive_id), None)
    
    if not archive:
        return jsonify({'error': 'NotFound', 'message': f'Archive {archive_id} not found'}), 404
    
    return jsonify(archive)


@app.route('/v1/archives', methods=['POST'])
@require_auth
def create_archive():
    """Crea un archivo archivado"""
    data = request.get_json() or {}
    archive_type = data.get('archiveType') or data.get('archive_type', 'Call')
    call_id = data.get('callId') or data.get('call_id')
    
    archive_id = f"archive_{secrets.token_hex(8)}"
    
    return jsonify({
        'archiveId': archive_id,
        'archiveType': archive_type,
        'status': 'Archived',
        'archivedAt': datetime.now().isoformat(),
        'callId': call_id
    }), 201


@app.route('/v1/archives/<archive_id>/restore', methods=['POST'])
@require_auth
def restore_archive(archive_id):
    """Restaura un archivo archivado"""
    return jsonify({
        'archiveId': archive_id,
        'status': 'Restoring',
        'restoreTime': datetime.now().isoformat()
    })


# ============================================================================
# REST Endpoints - Events Service
# ============================================================================

@app.route('/v1/events', methods=['GET'])
@require_auth
def get_events():
    """Obtiene lista de eventos"""
    mock_data = get_mock_data()
    events = mock_data.events
    
    # Filtrar por tipo si se proporciona
    event_type = request.args.get('type')
    if event_type:
        events = mock_data.get_events_by_type(event_type)
    
    # Filtrar por severidad si se proporciona
    severity = request.args.get('severity')
    if severity:
        events = mock_data.get_events_by_severity(severity)
    
    # Aplicar paginación
    offset = int(request.args.get('offset', 0))
    limit = request.args.get('limit', 50)  # Default 50 para eventos
    
    limit = int(limit)
    paginated_events = events[offset:offset + limit]
    
    return jsonify({
        'data': paginated_events,
        'total': len(events),
        'limit': limit,
        'offset': offset,
        'count': len(paginated_events)
    })


@app.route('/v1/events/<event_id>', methods=['GET'])
@require_auth
def get_event_by_id(event_id):
    """Obtiene un evento por ID"""
    mock_data = get_mock_data()
    event = next((e for e in mock_data.events if e['eventId'] == event_id), None)
    
    if not event:
        return jsonify({'error': 'NotFound', 'message': f'Event {event_id} not found'}), 404
    
    return jsonify(event)


@app.route('/v1/events/subscribe', methods=['POST'])
@require_auth
def subscribe_events():
    """Suscribe a eventos (equivalente a SubscribeAndConnectByOsLogin)"""
    data = request.get_json() or {}
    os_login = data.get('osLogin') or data.get('os_login')
    event_types = data.get('eventTypes', [])
    
    subscription_id = f"subscription_{secrets.token_hex(8)}"
    
    return jsonify({
        'subscriptionId': subscription_id,
        'osLogin': os_login,
        'eventTypes': event_types if event_types else ['all'],
        'status': 'Active',
        'createdAt': datetime.now().isoformat()
    }), 201


# Health check
@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    calls = get_mock_calls()
    mock_data = get_mock_data()
    return jsonify({
        'status': 'healthy',
        'service': 'ConnectAPI Mock Server',
        'audio_files_loaded': len(calls),
        'mock_data_location': str(MOCK_DATA_DIR),
        'audios_location': str(AUDIOS_DIR),
        'mock_users': len(mock_data.users),
        'mock_recordings': len(mock_data.recordings),
        'mock_events': len(mock_data.events)
    })


# ============================================================================
# SOAP Endpoints - Call Discovery Service
# ============================================================================

def parse_soap_request():
    """Parsea el request SOAP y extrae el método y parámetros"""
    try:
        soap_action = request.headers.get('SOAPAction', '').strip('"')
        xml_body = request.data.decode('utf-8')
        root = ET.fromstring(xml_body)
        
        # Namespaces
        namespaces = {
            'soapenv': 'http://schemas.xmlsoap.org/soap/envelope/',
            'con': 'http://www.nice.com/ConnectAPI'
        }
        
        # Extraer el método del body
        body = root.find('.//soapenv:Body', namespaces)
        if body is None:
            return None, None
        
        # Buscar el primer elemento hijo (el método)
        method_element = None
        for child in body:
            method_element = child
            break
        
        if method_element is None:
            return None, None
        
        method_name = method_element.tag.split('}')[-1] if '}' in method_element.tag else method_element.tag
        
        # Extraer parámetros
        params = {}
        for param in method_element:
            param_name = param.tag.split('}')[-1] if '}' in param.tag else param.tag
            params[param_name] = param.text
        
        return method_name, params
    except Exception as e:
        print(f"Error parsing SOAP request: {e}")
        return None, None


def create_soap_response(method_name: str, result_data: Dict) -> str:
    """Crea una respuesta SOAP válida"""
    # Construir XML de respuesta
    soap_response = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema">
    <soap:Body>
        <{method_name}Response xmlns="http://www.nice.com/ConnectAPI">
            <{method_name}Result>"""
    
    # Agregar datos del resultado como XML
    if isinstance(result_data, dict):
        for key, value in result_data.items():
            if isinstance(value, list):
                soap_response += f"\n                <{key}>"
                for item in value:
                    soap_response += f"\n                    <Interaction>"
                    for k, v in item.items():
                        soap_response += f"\n                        <{k}>{v}</{k}>"
                    soap_response += f"\n                    </Interaction>"
                soap_response += f"\n                </{key}>"
            elif isinstance(value, dict):
                soap_response += f"\n                <{key}>"
                for k, v in value.items():
                    soap_response += f"\n                    <{k}>{v}</{k}>"
                soap_response += f"\n                </{key}>"
            else:
                soap_response += f"\n                <{key}>{value}</{key}>"
    
    soap_response += f"""
            </{method_name}Result>
        </{method_name}Response>
    </soap:Body>
</soap:Envelope>"""
    
    return soap_response


# ============================================================================
# SOAP Endpoints - Generic Handler for All Services
# ============================================================================

def handle_soap_request(service_name: str):
    """
    Maneja requests SOAP genéricos para cualquier servicio
    Detecta el servicio basándose en la URL y maneja el método según SOAPAction
    """
    soap_action = request.headers.get('SOAPAction', '').strip('"')
    method_name, params = parse_soap_request()
    
    if not method_name:
        # Error en parsing
        error_response = """<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid SOAP request</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>"""
        return Response(error_response, mimetype='text/xml; charset=utf-8'), 400
    
    calls = get_mock_calls()
    mock_data = get_mock_data()
    result_data = {}
    
    # ========================================================================
    # Call Discovery Service
    # ========================================================================
    if service_name == 'CallDiscovery':
        if method_name == 'GetInteractionListByOsLogin':
            os_login = params.get('OsLogin') or params.get('osLogin')
            if os_login:
                filtered = [c for c in calls if c.get('osLogin') == os_login]
                result_data = {'Interactions': filtered}
            else:
                result_data = {'Interactions': calls[:10]}  # Default limit
        
        elif method_name == 'GetInteractionListByExternalCallId':
            external_call_id = params.get('ExternalCallId') or params.get('externalCallId')
            if external_call_id:
                filtered = [c for c in calls if c.get('externalCallId') == external_call_id]
                result_data = {'Interactions': filtered}
            else:
                result_data = {'Interactions': calls[:10]}
        
        elif method_name == 'GetInteractionListByBusinessData':
            business_data = params.get('BusinessData') or params.get('businessData')
            if business_data:
                filtered = [c for c in calls if str(c.get('category', '')) == str(business_data)]
                result_data = {'Interactions': filtered}
            else:
                result_data = {'Interactions': calls[:10]}
        
        elif method_name == 'GetInteractionListByComplete':
            complete_id = params.get('CompleteId') or params.get('completeId')
            if complete_id:
                filtered = [c for c in calls if c.get('completeId') == complete_id]
                result_data = {'Interactions': filtered}
            else:
                result_data = {'Interactions': calls[:10]}
        
        elif method_name == 'GetBusinessDataByInteractionId':
            interaction_id = params.get('InteractionId') or params.get('interactionId')
            interaction = next((c for c in calls if c['id'] == interaction_id or c.get('interactionId') == interaction_id), None)
            if interaction:
                result_data = {
                    'Category': interaction.get('category', ''),
                    'Title': interaction.get('title', ''),
                    'InteractionId': interaction.get('id', '')
                }
            else:
                result_data = {'Error': 'Interaction not found'}
        
        elif method_name == 'GetCompleteIdByInteractionId':
            interaction_id = params.get('InteractionId') or params.get('interactionId')
            interaction = next((c for c in calls if c['id'] == interaction_id or c.get('interactionId') == interaction_id), None)
            if interaction:
                result_data = {
                    'CompleteId': interaction.get('completeId', f"complete_{interaction.get('id', 'unknown')}"),
                    'InteractionId': interaction.get('id', '')
                }
            else:
                result_data = {'Error': 'Interaction not found'}
        
        elif method_name == 'GetCallInfo':
            call_id = params.get('CallId') or params.get('callId') or params.get('InteractionId') or params.get('interactionId')
            call = next((c for c in calls if c['id'] == call_id or c.get('callId') == call_id), None)
            if call:
                result_data = call
            else:
                result_data = {'Error': 'Call not found'}
        
        elif method_name.startswith('Multisite'):
            # Para métodos Multisite, por ahora devolvemos lo mismo que los métodos normales
            # En producción, esto requeriría configuración multisite
            if 'OsLogin' in method_name:
                os_login = params.get('OsLogin') or params.get('osLogin')
                filtered = [c for c in calls if c.get('osLogin') == os_login] if os_login else calls[:10]
                result_data = {'Interactions': filtered}
            elif 'ExternalCallId' in method_name:
                external_call_id = params.get('ExternalCallId') or params.get('externalCallId')
                filtered = [c for c in calls if c.get('externalCallId') == external_call_id] if external_call_id else calls[:10]
                result_data = {'Interactions': filtered}
            elif 'BusinessData' in method_name:
                business_data = params.get('BusinessData') or params.get('businessData')
                filtered = [c for c in calls if str(c.get('category', '')) == str(business_data)] if business_data else calls[:10]
                result_data = {'Interactions': filtered}
            else:
                result_data = {'Interactions': calls[:10]}
        
        else:
            result_data = {'Error': f'Method {method_name} not implemented for CallDiscovery'}
    
    # ========================================================================
    # Login Service
    # ========================================================================
    elif service_name == 'Login':
        if method_name == 'ClientLogin' or method_name == 'ClientLoginWithDomain':
            username = params.get('Username') or params.get('username')
            password = params.get('Password') or params.get('password')
            domain = params.get('Domain') or params.get('domain')
            
            # Simular login exitoso
            token = secrets.token_urlsafe(32)
            user = mock_data.get_user_by_os_login(username) if username else None
            
            result_data = {
                'LoginToken': token,
                'UserId': user['userId'] if user else f"user_{random.randint(10000, 99999)}",
                'SessionId': f"session_{secrets.token_hex(16)}",
                'ExpiresAt': (datetime.now() + timedelta(hours=8)).isoformat()
            }
        elif method_name == 'MultisiteClientLogin':
            username = params.get('Username') or params.get('username')
            token = secrets.token_urlsafe(32)
            result_data = {
                'LoginToken': token,
                'Sites': [{'SiteId': 'site1', 'SiteName': 'Main Site'}]
            }
        elif method_name == 'ClientLoginSSO':
            sso_token = params.get('SSOToken') or params.get('ssoToken')
            token = secrets.token_urlsafe(32)
            result_data = {
                'LoginToken': token,
                'UserId': f"user_{random.randint(10000, 99999)}"
            }
        else:
            result_data = {'Error': f'Method {method_name} not implemented for Login'}
    
    # ========================================================================
    # User Administration Service
    # ========================================================================
    elif service_name == 'UserAdministration':
        if method_name.startswith('Get'):
            # Métodos Get* - retornar datos
            if 'User' in method_name:
                user_id = params.get('UserId') or params.get('userId')
                user = mock_data.get_user_by_id(user_id) if user_id else None
                result_data = {'User': user} if user else {'Error': 'User not found'}
            elif 'Group' in method_name:
                group_id = params.get('GroupId') or params.get('groupId')
                group = mock_data.get_group_by_id(group_id) if group_id else None
                result_data = {'Group': group} if group else {'Error': 'Group not found'}
            elif 'Profile' in method_name:
                profile_id = params.get('ProfileId') or params.get('profileId')
                profile = mock_data.get_profile_by_id(profile_id) if profile_id else None
                result_data = {'Profile': profile} if profile else {'Error': 'Profile not found'}
            elif 'List' in method_name:
                # Métodos Get*List
                if 'User' in method_name:
                    result_data = {'Users': mock_data.users[:20]}
                elif 'Group' in method_name:
                    result_data = {'Groups': mock_data.groups}
                elif 'Profile' in method_name:
                    result_data = {'Profiles': mock_data.profiles}
        elif method_name.startswith('Add') or method_name.startswith('Create'):
            # Métodos Add*/Create* - simular creación exitosa
            result_data = {'Success': True, 'Id': f"new_{secrets.token_hex(8)}"}
        elif method_name.startswith('Update') or method_name.startswith('Modify'):
            # Métodos Update*/Modify* - simular actualización exitosa
            result_data = {'Success': True}
        elif method_name.startswith('Delete') or method_name.startswith('Remove'):
            # Métodos Delete*/Remove* - simular eliminación exitosa
            result_data = {'Success': True}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for UserAdministration'}
    
    # ========================================================================
    # User Data Discovery Service
    # ========================================================================
    elif service_name == 'UserDataDiscovery':
        if method_name == 'GetUserInfoByUserId':
            user_id = params.get('UserId') or params.get('userId')
            user = mock_data.get_user_by_id(user_id) if user_id else None
            result_data = {'UserInfo': user} if user else {'Error': 'User not found'}
        elif method_name == 'GetUserInfoByInteraction':
            interaction_id = params.get('InteractionId') or params.get('interactionId')
            call = next((c for c in calls if c['id'] == interaction_id), None)
            if call:
                os_login = call.get('osLogin')
                user = mock_data.get_user_by_os_login(os_login) if os_login else None
                result_data = {'UserInfo': user} if user else {'Error': 'User not found'}
            else:
                result_data = {'Error': 'Interaction not found'}
        elif method_name == 'GetUserInfoByComplete':
            complete_id = params.get('CompleteId') or params.get('completeId')
            call = next((c for c in calls if c.get('completeId') == complete_id), None)
            if call:
                os_login = call.get('osLogin')
                user = mock_data.get_user_by_os_login(os_login) if os_login else None
                result_data = {'UserInfo': user} if user else {'Error': 'User not found'}
            else:
                result_data = {'Error': 'Complete ID not found'}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for UserDataDiscovery'}
    
    # ========================================================================
    # Recording Control Service
    # ========================================================================
    elif service_name == 'RecordingControl':
        if method_name.startswith('Start'):
            # Métodos Start* - simular inicio de grabación
            recording_id = f"recording_{secrets.token_hex(8)}"
            result_data = {
                'RecordingId': recording_id,
                'Status': 'Recording',
                'StartTime': datetime.now().isoformat()
            }
        elif method_name.startswith('Stop'):
            # Métodos Stop* - simular detención de grabación
            recording_id = params.get('RecordingId') or params.get('recordingId')
            result_data = {
                'RecordingId': recording_id or f"recording_{secrets.token_hex(8)}",
                'Status': 'Stopped',
                'StopTime': datetime.now().isoformat()
            }
        elif method_name.startswith('Get'):
            # Métodos Get* - retornar información de grabación
            recording_id = params.get('RecordingId') or params.get('recordingId')
            recording = mock_data.get_recording_by_id(recording_id) if recording_id else None
            result_data = {'Recording': recording} if recording else {'Error': 'Recording not found'}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for RecordingControl'}
    
    # ========================================================================
    # Compliance Recording Control Service
    # ========================================================================
    elif service_name == 'ComplianceRecordingControl':
        if method_name.startswith('Get'):
            # Métodos Get* - retornar información de compliance
            result_data = {'ComplianceRecordings': mock_data.compliance_recordings[:10]}
        elif method_name.startswith('Archive') or method_name.startswith('Delete'):
            # Métodos Archive*/Delete* - simular operación exitosa
            result_data = {'Success': True}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for ComplianceRecordingControl'}
    
    # ========================================================================
    # Playback Service
    # ========================================================================
    elif service_name == 'Playback':
        if method_name.startswith('Start'):
            # Métodos Start* - simular inicio de reproducción
            session_id = f"playback_{secrets.token_hex(8)}"
            result_data = {
                'SessionId': session_id,
                'Status': 'Playing',
                'StartTime': datetime.now().isoformat()
            }
        elif method_name.startswith('Stop') or method_name.startswith('Pause'):
            # Métodos Stop*/Pause* - simular control de reproducción
            session_id = params.get('SessionId') or params.get('sessionId')
            result_data = {
                'SessionId': session_id or f"playback_{secrets.token_hex(8)}",
                'Status': 'Stopped' if 'Stop' in method_name else 'Paused'
            }
        elif method_name.startswith('Get'):
            # Métodos Get* - retornar información de sesión
            session_id = params.get('SessionId') or params.get('sessionId')
            session = next((s for s in mock_data.playback_sessions if s['sessionId'] == session_id), None) if session_id else None
            result_data = {'Session': session} if session else {'Sessions': mock_data.playback_sessions[:10]}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for Playback'}
    
    # ========================================================================
    # Archiving Service
    # ========================================================================
    elif service_name == 'Archiving':
        if method_name.startswith('Archive'):
            # Métodos Archive* - simular archivado exitoso
            archive_id = f"archive_{secrets.token_hex(8)}"
            result_data = {
                'ArchiveId': archive_id,
                'Status': 'Archived',
                'ArchivedAt': datetime.now().isoformat()
            }
        elif method_name.startswith('Restore'):
            # Métodos Restore* - simular restauración
            archive_id = params.get('ArchiveId') or params.get('archiveId')
            result_data = {
                'ArchiveId': archive_id or f"archive_{secrets.token_hex(8)}",
                'Status': 'Restoring'
            }
        elif method_name.startswith('Get'):
            # Métodos Get* - retornar información de archivo
            archive_id = params.get('ArchiveId') or params.get('archiveId')
            archive = next((a for a in mock_data.archives if a['archiveId'] == archive_id), None) if archive_id else None
            result_data = {'Archive': archive} if archive else {'Archives': mock_data.archives[:10]}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for Archiving'}
    
    # ========================================================================
    # Events Service
    # ========================================================================
    elif service_name == 'Events':
        if method_name.startswith('Get'):
            # Métodos Get* - retornar eventos
            event_type = params.get('EventType') or params.get('eventType')
            severity = params.get('Severity') or params.get('severity')
            
            if event_type:
                events = mock_data.get_events_by_type(event_type)
            elif severity:
                events = mock_data.get_events_by_severity(severity)
            else:
                events = mock_data.events[:50]
            
            result_data = {'Events': events}
        else:
            result_data = {'Error': f'Method {method_name} not implemented for Events'}
    
    # ========================================================================
    # Servicio no reconocido
    # ========================================================================
    else:
        result_data = {'Error': f'Service {service_name} not implemented'}
    
    return result_data


@app.route('/NICEConnectAPI/<path:service_path>', methods=['POST'])
@require_auth
def soap_generic_handler(service_path):
    """
    Endpoint SOAP genérico para todos los servicios
    Detecta el servicio basándose en la URL y maneja el método según SOAPAction
    """
    # Extraer nombre del servicio de la URL
    service_file = service_path.split('/')[-1] if '/' in service_path else service_path
    service_name = SOAP_SERVICES.get(service_file, service_file.replace('.svc', ''))
    
    method_name, params = parse_soap_request()
    
    if not method_name:
        # Error en parsing
        error_response = """<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Client</faultcode>
            <faultstring>Invalid SOAP request</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>"""
        return Response(error_response, mimetype='text/xml; charset=utf-8'), 400
    
    # Manejar el método SOAP
    result_data = handle_soap_method(service_name, method_name, params)
    
    # Si hay error, retornar fault
    if 'Error' in result_data:
        error_response = f"""<?xml version="1.0" encoding="utf-8"?>
<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
    <soap:Body>
        <soap:Fault>
            <faultcode>soap:Server</faultcode>
            <faultstring>{result_data['Error']}</faultstring>
        </soap:Fault>
    </soap:Body>
</soap:Envelope>"""
        return Response(error_response, mimetype='text/xml; charset=utf-8'), 501
    
    # Generar respuesta SOAP
    soap_response = create_soap_response(method_name, result_data)
    return Response(soap_response, mimetype='text/xml; charset=utf-8')


@app.route('/NICEConnectAPI/<path:service_path>', methods=['GET'])
def soap_wsdl_generic(service_path):
    """Devuelve un WSDL básico para cualquier servicio SOAP"""
    service_file = service_path.split('/')[-1] if '/' in service_path else service_path
    service_name = SOAP_SERVICES.get(service_file, service_file.replace('.svc', ''))
    
    wsdl = f"""<?xml version="1.0" encoding="utf-8"?>
<wsdl:definitions xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/" 
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/" 
                 xmlns:tns="http://www.nice.com/ConnectAPI"
                 targetNamespace="http://www.nice.com/ConnectAPI">
    <wsdl:types>
        <xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" targetNamespace="http://www.nice.com/ConnectAPI">
            <!-- Schema definitions for {service_name} -->
        </xsd:schema>
    </wsdl:types>
    <wsdl:service name="{service_name}Service">
        <wsdl:port name="{service_name}ServicePort" binding="tns:{service_name}ServiceBinding">
            <soap:address location="http://localhost:5000/NICEConnectAPI/{service_file}"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>"""
    return Response(wsdl, mimetype='text/xml; charset=utf-8')


@app.route('/NICEConnectAPI/CallDiscovery.svc', methods=['GET'])
def soap_wsdl():
    """Devuelve un WSDL básico para el servicio SOAP"""
    wsdl = """<?xml version="1.0" encoding="utf-8"?>
<wsdl:definitions xmlns:wsdl="http://schemas.xmlsoap.org/wsdl/" 
                 xmlns:soap="http://schemas.xmlsoap.org/wsdl/soap/" 
                 xmlns:tns="http://www.nice.com/ConnectAPI"
                 targetNamespace="http://www.nice.com/ConnectAPI">
    <wsdl:types>
        <xsd:schema xmlns:xsd="http://www.w3.org/2001/XMLSchema" targetNamespace="http://www.nice.com/ConnectAPI">
            <!-- Schema definitions would go here -->
        </xsd:schema>
    </wsdl:types>
    <wsdl:message name="GetCallInfoRequest">
        <wsdl:part name="parameters" element="tns:GetCallInfo"/>
    </wsdl:message>
    <wsdl:portType name="CallDiscoveryService">
        <wsdl:operation name="GetCallInfo">
            <wsdl:input message="tns:GetCallInfoRequest"/>
            <wsdl:output message="tns:GetCallInfoResponse"/>
        </wsdl:operation>
    </wsdl:portType>
    <wsdl:binding name="CallDiscoveryServiceBinding" type="tns:CallDiscoveryService">
        <soap:binding style="document" transport="http://schemas.xmlsoap.org/soap/http"/>
        <wsdl:operation name="GetCallInfo">
            <soap:operation soapAction="GetCallInfo"/>
        </wsdl:operation>
    </wsdl:binding>
    <wsdl:service name="CallDiscoveryService">
        <wsdl:port name="CallDiscoveryServicePort" binding="tns:CallDiscoveryServiceBinding">
            <soap:address location="http://localhost:5000/NICEConnectAPI/CallDiscovery.svc"/>
        </wsdl:port>
    </wsdl:service>
</wsdl:definitions>"""
    return Response(wsdl, mimetype='text/xml; charset=utf-8')


if __name__ == '__main__':
    # Verificar y crear estructura de datos mock si no existe
    if not MOCK_DATA_DIR.exists():
        print("=" * 60)
        print("Generando estructura de datos mock...")
        print("=" * 60)
        try:
            from mock_data_generator import create_mock_data_structure
            create_mock_data_structure(BASE_DIR)
            print()
        except Exception as e:
            print(f"Warning: No se pudo generar estructura de datos mock: {e}")
            print("Los datos se generaran en memoria al iniciar el servidor.")
            print()
    
    # Generar interactions.json desde audios si no existe
    call_discovery_interactions = MOCK_DATA_DIR / 'call_discovery' / 'interactions.json'
    if AUDIOS_DIR.exists() and not call_discovery_interactions.exists():
        try:
            interactions = load_audio_files()
            if interactions:
                (MOCK_DATA_DIR / 'call_discovery').mkdir(parents=True, exist_ok=True)
                import json
                with open(call_discovery_interactions, 'w', encoding='utf-8') as f:
                    json.dump(interactions, f, indent=2, ensure_ascii=False, default=str)
                print(f"[OK] Generado interactions.json desde audios ({len(interactions)} interacciones)")
        except Exception as e:
            print(f"Warning: No se pudo generar interactions.json: {e}")
    
    print("=" * 60)
    print("ConnectAPI Mock Server")
    print("=" * 60)
    print(f"Base directory: {BASE_DIR}")
    print(f"Mock data directory: {MOCK_DATA_DIR}")
    print(f"Audios directory: {AUDIOS_DIR}")
    print(f"Audio files found: {len(get_mock_calls())}")
    print(f"Mock credentials: {list(MOCK_CREDENTIALS.keys())}")
    print("=" * 60)
    print("\nEndpoints REST disponibles:")
    print("  AUTENTICACION:")
    print("    POST /oauth/token - Obtener token OAuth2")
    print("    GET  /health - Health check")
    print("  CALL DISCOVERY SERVICE:")
    print("    GET  /v1/calls - Lista de llamadas")
    print("    GET  /v1/calls/<id> - Detalles de llamada")
    print("    GET  /v1/calls/search?q=query - Buscar llamadas")
    print("    GET  /v1/interactions - Lista de interacciones")
    print("    GET  /v1/interactions/<id> - Detalles de interaccion")
    print("    GET  /v1/interactions/<id>/businessData - Business data")
    print("    GET  /v1/interactions/<id>/userInfo - User info")
    print("    GET  /v1/interactions/<id>/completeId - Complete ID")
    print("    GET  /v1/interactions/byComplete?completeId=... - Por Complete ID")
    print("  LOGIN SERVICE:")
    print("    POST /v1/login - Login de usuario")
    print("  USER ADMINISTRATION SERVICE:")
    print("    GET  /v1/users - Lista de usuarios")
    print("    GET  /v1/users/<id> - Usuario por ID")
    print("    GET  /v1/groups - Lista de grupos")
    print("    GET  /v1/groups/<id> - Grupo por ID")
    print("    GET  /v1/profiles - Lista de perfiles")
    print("    GET  /v1/profiles/<id> - Perfil por ID")
    print("  USER DATA DISCOVERY SERVICE:")
    print("    GET  /v1/users/<id>/info - User info por User ID")
    print("  RECORDING CONTROL SERVICE:")
    print("    GET  /v1/recordings - Lista de grabaciones")
    print("    GET  /v1/recordings/<id> - Grabacion por ID")
    print("    POST /v1/recordings/start - Iniciar grabacion")
    print("    POST /v1/recordings/<id>/stop - Detener grabacion")
    print("  COMPLIANCE RECORDING SERVICE:")
    print("    GET  /v1/compliance/recordings - Lista de grabaciones de compliance")
    print("    GET  /v1/compliance/recordings/<id> - Grabacion de compliance por ID")
    print("  PLAYBACK SERVICE:")
    print("    GET  /v1/playback/sessions - Lista de sesiones de reproducción")
    print("    GET  /v1/playback/sessions/<id> - Sesión de reproducción por ID")
    print("    POST /v1/playback/start - Iniciar reproducción")
    print("    POST /v1/playback/sessions/<id>/stop - Detener reproducción")
    print("  ARCHIVING SERVICE:")
    print("    GET  /v1/archives - Lista de archivos archivados")
    print("    GET  /v1/archives/<id> - Archivo archivado por ID")
    print("    POST /v1/archives - Crear archivo")
    print("    POST /v1/archives/<id>/restore - Restaurar archivo")
    print("  EVENTS SERVICE:")
    print("    GET  /v1/events - Lista de eventos")
    print("    GET  /v1/events/<id> - Evento por ID")
    print("    POST /v1/events/subscribe - Suscribir a eventos")
    print("\nEndpoints SOAP disponibles (todos los servicios):")
    print("  POST /NICEConnectAPI/<service>.svc - Endpoints SOAP genericos")
    print("    Servicios: Login, UserAdministration, CallDiscovery, UserDataDiscovery,")
    print("               RecordingControl, ComplianceRecordingControl, Playback,")
    print("               Archiving, Events")
    print("  GET  /NICEConnectAPI/<service>.svc?wsdl - WSDL de cada servicio")
    print(f"\nIniciando servidor en http://{MOCK_SERVER_HOST}:{MOCK_SERVER_PORT}")
    print("=" * 60)
    
    app.run(debug=True, host=MOCK_SERVER_HOST, port=MOCK_SERVER_PORT)

