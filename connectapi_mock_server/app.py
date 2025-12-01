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

from flask import Flask, request, jsonify, send_file, abort
from flask_cors import CORS
import hashlib

app = Flask(__name__)
CORS(app)

# Configuración
AUDIOS_DIR = Path(__file__).parent.parent / "audios"
MOCK_TOKENS = {}  # Almacena tokens válidos: {token: {expires_at, client_id}}
MOCK_CREDENTIALS = {
    # Credenciales por defecto para testing
    "test_client": "test_secret",
    # Se pueden agregar más desde archivo de configuración
}

# Cargar credenciales desde archivo si existe
CONFIG_FILE = Path(__file__).parent / "mock_config.json"
if CONFIG_FILE.exists():
    with open(CONFIG_FILE, 'r') as f:
        config = json.load(f)
        MOCK_CREDENTIALS.update(config.get('credentials', {}))

# Cache de datos mock de llamadas
MOCK_CALLS_CACHE = None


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
        
        audio_files.append({
            'id': call_id,
            'callId': call_id,
            'interactionId': call_id,
            'title': title.replace('_', ' '),
            'category': category,
            'language': lang,
            'startTime': modified_time.isoformat(),
            'startDateTime': modified_time.isoformat(),
            'timestamp': modified_time.isoformat(),
            'duration': f"{random.randint(60, 600)}",  # 1-10 minutos
            'direction': 'inbound' if 'support' in category or 'regulatory' in category else 'outbound',
            'status': 'completed',
            'filePath': str(audio_file),
            'fileName': audio_file.name,
            'fileSize': file_size,
            'transcript': transcript,
            'hasRecording': True,
            'hasTranscript': True
        })
    
    return audio_files


def generate_mock_transcript(category: str, lang: str, title: str) -> str:
    """Genera una transcripción mock basada en la categoría y título"""
    # Transcripciones básicas según categoría
    transcripts = {
        'onboarding': {
            'en': "Banker: Good morning, thank you for choosing our bank. How can I assist you today? Client: I'm interested in opening an account. Banker: Excellent! Let me gather some information from you.",
            'es': "Banquero: Buenos días, bienvenido a nuestro banco. ¿En qué puedo ayudarle? Cliente: Estoy interesado en abrir una cuenta. Banquero: Excelente, déjeme recopilar algunos datos."
        },
        'transfers': {
            'en': "Agent: Thank you for calling. How can I help you? Client: I need to make a transfer. Agent: I can help you with that. What's the amount?",
            'es': "Agente: Gracias por llamar. ¿Cómo puedo ayudarle? Cliente: Necesito hacer una transferencia. Agente: Con gusto le ayudo. ¿Cuál es el monto?"
        },
        'activity_report': {
            'en': "Banker: Good afternoon. I understand you'd like to discuss your portfolio? Client: Yes, I've been thinking about diversifying. Banker: That's a valid concern. Let me review your current situation.",
            'es': "Banquero: Buenas tardes. Entiendo que quiere revisar su portafolio. Cliente: Sí, he estado pensando en diversificar. Banquero: Es una preocupación válida. Déjeme revisar su situación."
        },
        'app_support': {
            'en': "Support: Thank you for calling technical support. How can I help you? Client: I'm having trouble with the mobile app. Support: I understand. Let me help you resolve this.",
            'es': "Soporte: Gracias por llamar al soporte técnico. ¿Cómo puedo ayudarle? Cliente: Tengo problemas con la aplicación móvil. Soporte: Entiendo, le ayudo a resolverlo."
        },
        'regulatory': {
            'en': "Banker: Hello, this is the compliance department. We need to update some information for regulatory purposes. Client: What information do you need?",
            'es': "Banquero: Hola, departamento de cumplimiento. Necesitamos actualizar información por requisitos regulatorios. Cliente: ¿Qué información necesitan?"
        }
    }
    
    return transcripts.get(category, {}).get(lang, "Transcript not available")


def get_mock_calls() -> List[Dict]:
    """Obtiene la lista de llamadas mock (cache)"""
    global MOCK_CALLS_CACHE
    
    if MOCK_CALLS_CACHE is None:
        MOCK_CALLS_CACHE = load_audio_files()
    
    return MOCK_CALLS_CACHE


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
    
    # Filtrar por fecha
    start_date_str = request.args.get('startDate')
    end_date_str = request.args.get('endDate')
    
    if start_date_str:
        try:
            start_date = datetime.fromisoformat(start_date_str.replace('Z', '+00:00'))
        except:
            start_date = None
    else:
        # Default: día anterior
        yesterday = datetime.now() - timedelta(days=1)
        start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    
    if end_date_str:
        try:
            end_date = datetime.fromisoformat(end_date_str.replace('Z', '+00:00'))
        except:
            end_date = None
    else:
        # Default: fin del día anterior
        yesterday = datetime.now() - timedelta(days=1)
        end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    # Filtrar llamadas por fecha
    filtered_calls = []
    for call in calls:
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
    
    return jsonify({
        'data': filtered_calls,
        'total': len(filtered_calls),
        'limit': int(limit) if limit else None,
        'offset': offset
    })


@app.route('/v1/calls/<call_id>', methods=['GET'])
@require_auth
def get_call_by_id(call_id):
    """Obtiene detalles de una llamada específica"""
    calls = get_mock_calls()
    
    # Buscar llamada por ID
    call = next((c for c in calls if c['id'] == call_id or c['callId'] == call_id), None)
    
    if not call:
        return jsonify({'error': 'NotFound', 'message': f'Call {call_id} not found'}), 404
    
    # Retornar detalles completos (sin transcript, se obtiene por endpoint separado)
    call_details = {k: v for k, v in call.items() if k != 'transcript'}
    return jsonify(call_details)


@app.route('/v1/calls/<call_id>/transcript', methods=['GET'])
@require_auth
def get_call_transcript(call_id):
    """Obtiene la transcripción de una llamada"""
    calls = get_mock_calls()
    
    call = next((c for c in calls if c['id'] == call_id or c['callId'] == call_id), None)
    
    if not call:
        return jsonify({'error': 'NotFound', 'message': f'Call {call_id} not found'}), 404
    
    return jsonify({
        'callId': call_id,
        'transcript': call.get('transcript', 'Transcript not available'),
        'language': call.get('language', 'en'),
        'confidence': 0.95
    })


@app.route('/v1/calls/<call_id>/recording', methods=['GET'])
@require_auth
def get_call_recording(call_id):
    """Obtiene la grabación de audio de una llamada"""
    calls = get_mock_calls()
    
    call = next((c for c in calls if c['id'] == call_id or c['callId'] == call_id), None)
    
    if not call:
        return jsonify({'error': 'NotFound', 'message': f'Call {call_id} not found'}), 404
    
    file_path = call.get('filePath')
    if not file_path or not os.path.exists(file_path):
        return jsonify({'error': 'NotFound', 'message': 'Recording file not found'}), 404
    
    # Obtener formato solicitado
    format_param = request.args.get('format', 'mp4')
    
    # Servir el archivo
    return send_file(
        file_path,
        mimetype='audio/mpeg' if format_param == 'mp3' else 'video/mp4',
        as_attachment=False
    )


@app.route('/v1/interactions', methods=['GET'])
@require_auth
def get_interactions():
    """Obtiene lista de interacciones (similar a calls)"""
    # Por ahora, retornar lo mismo que calls
    return get_calls()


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
    
    limit = request.args.get('limit')
    if limit:
        filtered_calls = filtered_calls[:int(limit)]
    
    return jsonify({
        'data': filtered_calls,
        'total': len(filtered_calls),
        'query': query
    })


# Health check
@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'ConnectAPI Mock Server',
        'audio_files_loaded': len(get_mock_calls())
    })


if __name__ == '__main__':
    print("=" * 60)
    print("ConnectAPI Mock Server")
    print("=" * 60)
    print(f"Audios directory: {AUDIOS_DIR}")
    print(f"Audio files found: {len(get_mock_calls())}")
    print(f"Mock credentials: {list(MOCK_CREDENTIALS.keys())}")
    print("=" * 60)
    print("\nEndpoints disponibles:")
    print("  POST /oauth/token - Obtener token OAuth2")
    print("  GET  /v1/calls - Lista de llamadas")
    print("  GET  /v1/calls/<id> - Detalles de llamada")
    print("  GET  /v1/calls/<id>/transcript - Transcripción")
    print("  GET  /v1/calls/<id>/recording - Grabación de audio")
    print("  GET  /v1/interactions - Lista de interacciones")
    print("  GET  /v1/calls/search?q=query - Buscar llamadas")
    print("  GET  /health - Health check")
    print("\nIniciando servidor en http://localhost:5000")
    print("=" * 60)
    
    app.run(debug=True, host='0.0.0.0', port=5000)

