"""
Script de prueba para todos los endpoints de ConnectAPI
Verifica que la autenticacion funcione correctamente y prueba TODOS los endpoints
disponibles en el servidor mock (REST y SOAP)
"""

import sys
import os
import argparse
import requests
from pathlib import Path

# Establecer variable de entorno para indicar que usamos mock server
# Esto debe hacerse ANTES de importar ConnectAPIClient
os.environ['USE_MOCK_SERVER'] = 'true'

# Agregar el directorio del m?dulo al path
sys.path.insert(0, str(Path(__file__).parent))

from connectapi_module.client import ConnectAPIClient
from connectapi_module.singlestore_db import SingleStoreDB

def test_health_check(base_url):
    """Prueba el endpoint de health check"""
    print("1. Probando GET /health (Health Check)...")
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        response.raise_for_status()
        data = response.json()
        print(f"   [OK] Health check exitoso")
        print(f"   - Estado: {data.get('status', 'N/A')}")
        print(f"   - Servicio: {data.get('service', 'N/A')}")
        print(f"   - Archivos de audio cargados: {data.get('audio_files_loaded', 0)}")
        return True
    except Exception as e:
        print(f"   [ERROR] Error en health check: {e}")
        return False


def test_oauth_token(base_url, client_id, client_secret):
    """Prueba el endpoint de OAuth2 token"""
    print("2. Probando POST /oauth/token (OAuth2 Authentication)...")
    try:
        response = requests.post(
            f"{base_url}/oauth/token",
            data={
                'grant_type': 'client_credentials',
                'client_id': client_id,
                'client_secret': client_secret
            },
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            timeout=5
        )
        response.raise_for_status()
        data = response.json()
        token = data.get('access_token')
        print(f"   [OK] Token OAuth2 obtenido exitosamente")
        print(f"   - Token: {token[:30]}...")
        print(f"   - Token type: {data.get('token_type', 'N/A')}")
        print(f"   - Expires in: {data.get('expires_in', 'N/A')} segundos")
        return token
    except Exception as e:
        print(f"   [ERROR] Error obteniendo token: {e}")
        return None


def test_authentication_and_audio_consumption(persist_to_db: bool = False):
    """
    Prueba la autenticacion y consumo de audios usando el modulo
    
    Args:
        persist_to_db: Si es True, intenta persistir los datos en SingleStore DB.
                      Si es False, omite la persistencia en base de datos.
    """
    
    print("=" * 70)
    print("Prueba COMPLETA de TODOS los Endpoints del Servidor Mock")
    print("=" * 70)
    if persist_to_db:
        print("[INFO] Modo de persistencia en SingleStore DB: HABILITADO")
    else:
        print("[INFO] Modo de persistencia en SingleStore DB: DESHABILITADO")
    print()
    
    # Configurar el cliente para usar el servidor mock
    # Intentar usar configuración central primero
    try:
        import sys
        root_dir = Path(__file__).parent
        if str(root_dir) not in sys.path:
            sys.path.insert(0, str(root_dir))
        from config import get_config
        _config = get_config()
        # Usar mock_server_client_url que siempre usa localhost para conexiones del cliente
        base_url = _config.mock_server_client_url
        # Crear configuración compatible con ConnectAPIConfig
        config_path = None  # Usar configuración central
    except ImportError:
        # Fallback a archivo local
        config_path = Path(__file__).parent / "connectapi_module" / "connectapi_config_mock.json"
        if not config_path.exists():
            print(f"[ERROR] Error: No se encontro el archivo de configuracion: {config_path}")
            return False
        base_url = "http://localhost:5000"
    test_results = {}
    
    try:
        # 1. Health Check
        print()
        test_results['health'] = test_health_check(base_url)
        print()
        
        # 2. OAuth Token (directo)
        print()
        test_results['oauth_token'] = test_oauth_token(base_url, "test_client", "test_secret")
        if not test_results['oauth_token']:
            print("[ERROR] No se pudo obtener token, abortando pruebas")
            return False
        print()
        
        # 3. Inicializar cliente y obtener credenciales de seguridad
        print("3. Inicializando cliente ConnectAPI con configuracion mock...")
        # La variable de entorno USE_MOCK_SERVER ya está establecida al inicio del archivo
        # Si config_path es None, pasar None directamente (no convertir a string)
        client_config_path = config_path if config_path is not None else None
        client = ConnectAPIClient(config_path=client_config_path)
        print(f"   [OK] Cliente inicializado")
        print(f"   - Base URL: {client.config.base_url}")
        print(f"   - Client ID: {client.config.client_id}")
        print()
        
        # 4. Obtener token OAuth usando el m?dulo (CREDENCIALES DE SEGURIDAD)
        print("4. Obteniendo credenciales de seguridad (OAuth Token)...")
        print("   (Este token se usar? AUTOM?TICAMENTE en todas las peticiones posteriores)")
        token = client.auth.get_access_token()
        print(f"   [OK] Token OAuth obtenido exitosamente: {token[:30]}...")
        print(f"   - Token type: {client.auth._token_type}")
        print(f"   - Token completo: {token[:50]}...")
        print(f"   [OK] El cliente usara automaticamente este token en todas las peticiones")
        print(f"   [OK] Todas las peticiones posteriores incluiran: Authorization: Bearer {token[:30]}...")
        test_results['module_auth'] = True
        print()
        
        # 4b. Inicializar conexi?n a SingleStore para persistencia (opcional)
        db = None
        if persist_to_db:
            print("4b. Inicializando conexion a SingleStore para persistencia...")
            try:
                db = SingleStoreDB(client.config)
                db.connect()
                print(f"   [OK] Conexi?n a SingleStore establecida")
                print(f"   - Host: {client.config.singlestore_host}")
                print(f"   - Puerto: {client.config.singlestore_port}")
                print(f"   - Base de datos: {client.config.singlestore_database}")
                test_results['db_connection'] = True
            except Exception as e:
                print(f"   [WARNING] No se pudo conectar a SingleStore: {e}")
                print(f"   - Los datos no se persistir?n en la base de datos")
                print(f"   - Verifica la configuracion en connectapi_config_mock.json")
                test_results['db_connection'] = False
                db = None
            print()
        else:
            print("4b. Persistencia en SingleStore DB: DESHABILITADA (usar --persist-db para habilitar)")
            print()
        
        # 5. GET /v1/calls - Lista de llamadas (sin filtros de fecha para obtener todas)
        print("5. Probando GET /v1/calls (Lista de llamadas - TODAS)...")
        # Probar sin fechas ni limit para obtener todas las llamadas disponibles
        calls_response = client.get_calls(start_date=None, end_date=None, limit=None)
        calls = calls_response.get('data', [])
        total_calls = calls_response.get('total', 0)
        count = calls_response.get('count', len(calls))
        limit = calls_response.get('limit')
        offset = calls_response.get('offset', 0)
        
        print(f"   [OK] Llamadas obtenidas: {len(calls)}")
        print(f"   - Total disponible: {total_calls}")
        print(f"   - Count en respuesta: {count}")
        print(f"   - Limit: {limit if limit else 'Sin limite'}")
        print(f"   - Offset: {offset}")
        
        # Verificar estructura de respuesta
        if 'data' in calls_response and 'total' in calls_response:
            print(f"   [OK] Estructura de respuesta correcta (data, total)")
        else:
            print(f"   [WARNING] Estructura de respuesta inesperada")
        
        # Persistir en SingleStore
        if db and calls:
            try:
                persisted_count = 0
                for call in calls:
                    db.insert_interaction(call)
                    persisted_count += 1
                print(f"   [OK] {persisted_count} interacciones persistidas en SingleStore")
                # Log del request
                db.insert_api_request('/v1/calls', 'GET', {'startDate': None, 'endDate': None}, calls_response, 200)
            except Exception as e:
                print(f"   [WARNING] Error persistiendo en SingleStore: {e}")
        
        test_results['get_calls'] = len(calls) > 0
        if calls:
            print(f"   - Primera llamada: {calls[0].get('title', 'N/A')}")
        print()
        
        # 6. GET /v1/calls/<id> - Detalles de llamada
        if calls:
            call_id = calls[0].get('id')
            print(f"6. Probando GET /v1/calls/<id> (GetCallInfo: {call_id})...")
            call_details = client.get_call_by_id(call_id)
            print(f"   [OK] Llamada obtenida: {call_details.get('title', 'N/A')}")
            print(f"   - ID: {call_details.get('id', 'N/A')}")
            print(f"   - Duraci?n: {call_details.get('duration', 'N/A')} segundos")
            test_results['get_call_by_id'] = True
            print()
        
        # 7. GET /v1/interactions - Lista de interacciones
        print("7. Probando GET /v1/interactions (Lista de interacciones)...")
        interactions_response = client.get_interactions(limit=10)
        interactions = interactions_response.get('data', [])
        total_interactions = interactions_response.get('total', 0)
        count = interactions_response.get('count', len(interactions))
        
        print(f"   [OK] Interacciones obtenidas: {len(interactions)}")
        print(f"   - Total disponible: {total_interactions}")
        print(f"   - Count en respuesta: {count}")
        test_results['get_interactions'] = len(interactions) > 0
        if interactions:
            print(f"   - Primera interaccion: {interactions[0].get('title', 'N/A')}")
            interaction_id = interactions[0].get('id')
            
            # 7a. GET /v1/interactions?osLogin=... - Filtrar por OS Login
            if interactions[0].get('osLogin'):
                os_login = interactions[0].get('osLogin')
                print(f"7a. Probando GET /v1/interactions?osLogin=... (GetInteractionListByOsLogin: {os_login})...")
                filtered_response = client.get_interactions(osLogin=os_login, limit=5)
                filtered_interactions = filtered_response.get('data', [])
                print(f"   [OK] Interacciones filtradas por OS Login: {len(filtered_interactions)}")
                test_results['get_interactions_by_oslogin'] = len(filtered_interactions) > 0
                print()
            
            # 7b. GET /v1/interactions?externalCallId=... - Filtrar por External Call ID
            external_call_id = interactions[0].get('externalCallId')
            if external_call_id:
                print(f"7b. Probando GET /v1/interactions?externalCallId=... (GetInteractionListByExternalCallId: {external_call_id})...")
                try:
                    filtered_response = client.get_interactions(externalCallId=external_call_id, limit=5)
                    filtered_interactions = filtered_response.get('data', [])
                    total_filtered = filtered_response.get('total', 0)
                    print(f"   [OK] Interacciones filtradas por External Call ID: {len(filtered_interactions)} (total: {total_filtered})")
                    
                    # Verificar que al menos se encontro una interaccion con ese externalCallId
                    if len(filtered_interactions) > 0:
                        # Verificar que la interaccion encontrada tiene el externalCallId correcto
                        found_match = any(
                            item.get('externalCallId') == external_call_id 
                            for item in filtered_interactions
                        )
                        if found_match:
                            print(f"   [OK] Se encontro al menos una interaccion con externalCallId={external_call_id}")
                            test_results['get_interactions_by_external_call_id'] = True
                        else:
                            print(f"   [WARNING] Se encontraron interacciones pero ninguna tiene externalCallId={external_call_id}")
                            print(f"   - ExternalCallIds encontrados: {[item.get('externalCallId') for item in filtered_interactions[:3]]}")
                            test_results['get_interactions_by_external_call_id'] = False
                    else:
                        print(f"   [WARNING] No se encontraron interacciones con externalCallId={external_call_id}")
                        print(f"   - Verificando si el externalCallId existe en las interacciones disponibles...")
                        # Buscar en todas las interacciones si existe ese externalCallId
                        all_external_ids = [item.get('externalCallId') for item in interactions if item.get('externalCallId')]
                        if external_call_id in all_external_ids:
                            print(f"   [ERROR] El externalCallId existe pero el filtro no lo encontro")
                            test_results['get_interactions_by_external_call_id'] = False
                        else:
                            print(f"   [WARNING] El externalCallId no existe en ninguna interaccion disponible")
                            # La prueba pasa si el endpoint responde correctamente
                            test_results['get_interactions_by_external_call_id'] = True
                except Exception as e:
                    print(f"   [ERROR] Error al obtener interacciones por externalCallId: {e}")
                    test_results['get_interactions_by_external_call_id'] = False
                print()
            else:
                print("7b. Probando GET /v1/interactions?externalCallId=... (GetInteractionListByExternalCallId)...")
                print(f"   [WARNING] No hay externalCallId en la primera interaccion, probando con un valor de prueba...")
                # Probar con un externalCallId que no existe para verificar que el filtro funciona
                test_external_id = "test_external_id_12345"
                try:
                    filtered_response = client.get_interactions(externalCallId=test_external_id, limit=5)
                    filtered_interactions = filtered_response.get('data', [])
                    # La prueba pasa si el endpoint responde correctamente (aunque no encuentre resultados)
                    test_results['get_interactions_by_external_call_id'] = True
                    print(f"   [OK] Endpoint responde correctamente (0 resultados para externalCallId inexistente)")
                except Exception as e:
                    print(f"   [ERROR] Error al probar endpoint: {e}")
                    test_results['get_interactions_by_external_call_id'] = False
                print()
            
            # 7c. GET /v1/interactions/<id> - Detalles de interaccion
            print(f"7c. Probando GET /v1/interactions/<id> (Detalles de interaccion: {interaction_id})...")
            interaction_details = client.get_interaction_by_id(interaction_id)
            print(f"   [OK] Interaccion obtenida")
            print(f"   - ID: {interaction_details.get('id', 'N/A')}")
            print(f"   - Titulo: {interaction_details.get('title', 'N/A')}")
            test_results['get_interaction_by_id'] = True
            print()
            
            # 7d. GET /v1/interactions/<id>/businessData
            print(f"7d. Probando GET /v1/interactions/<id>/businessData (GetBusinessDataByInteractionId: {interaction_id})...")
            business_data_response = client.get_business_data_by_interaction_id(interaction_id)
            print(f"   [OK] Business data obtenido")
            # El API real devuelve Category, Title, InteractionId (segun implementacion SOAP)
            category = business_data_response.get('Category') or business_data_response.get('category')
            title = business_data_response.get('Title') or business_data_response.get('title')
            interaction_id_bd = business_data_response.get('InteractionId') or business_data_response.get('interactionId')
            print(f"   - Interaction ID: {interaction_id_bd}")
            print(f"   - Category: {category}")
            print(f"   - Title: {title}")
            # La prueba pasa si se obtienen los campos esperados
            has_business_data = bool(category or title or interaction_id_bd)
            print(f"   - Tiene business data: {has_business_data}")
            test_results['get_business_data'] = has_business_data
            print()
            
            # 7e. GET /v1/interactions/<id>/userInfo
            print(f"7e. Probando GET /v1/interactions/<id>/userInfo (GetUserInfoByInteraction: {interaction_id})...")
            user_info = client.get_user_info_by_interaction(interaction_id)
            print(f"   [OK] User info obtenido")
            print(f"   - OS Login: {user_info.get('osLogin', 'N/A')}")
            print(f"   - User ID: {user_info.get('userId', 'N/A')}")
            test_results['get_user_info'] = True
            print()
            
            # 7f. GET /v1/interactions/<id>/completeId
            print(f"7f. Probando GET /v1/interactions/<id>/completeId (GetCompleteIdByInteractionId: {interaction_id})...")
            complete_id_response = client.get_complete_id_by_interaction_id(interaction_id)
            complete_id = complete_id_response.get('completeId')
            print(f"   [OK] Complete ID obtenido")
            print(f"   - Complete ID: {complete_id}")
            test_results['get_complete_id'] = True
            print()
            
            # 7g. GET /v1/interactions/byComplete?completeId=...
            if complete_id:
                print(f"7g. Probando GET /v1/interactions/byComplete?completeId=... (GetInteractionListByComplete)...")
                complete_interactions = client.get_interactions_by_complete(complete_id, limit=5)
                complete_list = complete_interactions.get('data', [])
                print(f"   [OK] Interacciones por Complete ID obtenidas: {len(complete_list)}")
                test_results['get_interactions_by_complete'] = len(complete_list) > 0
                print()
        
        # 8. GET /v1/calls/search - B?squeda de llamadas
        print("8. Probando GET /v1/calls/search (B?squeda de llamadas)...")
        search_response = client.search_calls(query="bank")
        search_results = search_response.get('data', [])
        total_results = search_response.get('total', 0)
        query = search_response.get('query', 'N/A')
        count = search_response.get('count', len(search_results))
        
        print(f"   [OK] B?squeda completada")
        print(f"   - Query: {query}")
        print(f"   - Resultados encontrados: {len(search_results)}")
        print(f"   - Total disponible: {total_results}")
        print(f"   - Count en respuesta: {count}")
        test_results['search_calls'] = True
        if search_results:
            print(f"   - Primer resultado: {search_results[0].get('title', 'N/A')}")
        print()
        
        # ========================================================================
        # LOGIN SERVICE
        # ========================================================================
        print("=" * 70)
        print("LOGIN SERVICE")
        print("=" * 70)
        print()
        
        # 9. POST /v1/login - Login de usuario
        print("9. Probando POST /v1/login (ClientLogin)...")
        # El login no requiere autenticacion OAuth, asi que lo probamos directamente
        try:
            # Hacer la peticion directamente sin autenticacion
            login_url = f"{base_url}/v1/login"
            login_data = {
                "username": "test_user",
                "password": "test_password"
            }
            login_response = requests.post(login_url, json=login_data)
            
            if login_response.status_code == 200:
                login_result = login_response.json()
                login_token = login_result.get('loginToken')
                print(f"   [OK] Login exitoso")
                print(f"   - Login Token: {login_token[:30] if login_token else 'N/A'}...")
                print(f"   - User ID: {login_result.get('userId', 'N/A')}")
                test_results['login'] = login_token is not None
            else:
                print(f"   [ERROR] Login fall?: {login_response.status_code}")
                print(f"   - Respuesta: {login_response.text}")
                test_results['login'] = False
        except Exception as e:
            print(f"   [ERROR] Error en login: {e}")
            test_results['login'] = False
        print()
        
        # ========================================================================
        # USER ADMINISTRATION SERVICE
        # ========================================================================
        print("=" * 70)
        print("USER ADMINISTRATION SERVICE")
        print("=" * 70)
        print()
        
        # 10. GET /v1/users - Lista de usuarios
        print("10. Probando GET /v1/users (Lista de usuarios)...")
        users_response = client.get_users(limit=10)
        users = users_response.get('data', [])
        print(f"   [OK] Usuarios obtenidos: {len(users)}")
        print(f"   - Total: {users_response.get('total', 0)}")
        
        # Persistir usuarios en SingleStore
        if db and users:
            try:
                persisted_count = 0
                for user in users:
                    db.insert_user(user)
                    persisted_count += 1
                print(f"   [OK] {persisted_count} usuarios persistidos en SingleStore")
                db.insert_api_request('/v1/users', 'GET', {'limit': 10}, users_response, 200)
            except Exception as e:
                print(f"   [WARNING] Error persistiendo usuarios: {e}")
        
        test_results['get_users'] = len(users) > 0
        if users:
            print(f"   - Primer usuario: {users[0].get('osLogin', 'N/A')}")
        print()
        
        # 11. GET /v1/users/<id> - Usuario por ID
        if users:
            test_user_id = users[0].get('userId')
            print(f"11. Probando GET /v1/users/<id> (Usuario: {test_user_id})...")
            user_details = client.get_user_by_id(test_user_id)
            print(f"   [OK] Usuario obtenido: {user_details.get('osLogin', 'N/A')}")
            test_results['get_user_by_id_admin'] = True
            print()
        
        # 12. GET /v1/groups - Lista de grupos
        print("12. Probando GET /v1/groups (Lista de grupos)...")
        groups_response = client.get_groups()
        groups = groups_response.get('data', [])
        print(f"   [OK] Grupos obtenidos: {len(groups)}")
        test_results['get_groups'] = len(groups) > 0
        if groups:
            print(f"   - Primer grupo: {groups[0].get('groupName', 'N/A')}")
        print()
        
        # 13. GET /v1/profiles - Lista de perfiles
        print("13. Probando GET /v1/profiles (Lista de perfiles)...")
        profiles_response = client.get_profiles()
        profiles = profiles_response.get('data', [])
        print(f"   [OK] Perfiles obtenidos: {len(profiles)}")
        test_results['get_profiles'] = len(profiles) > 0
        if profiles:
            print(f"   - Primer perfil: {profiles[0].get('profileName', 'N/A')}")
        print()
        
        # ========================================================================
        # USER DATA DISCOVERY SERVICE
        # ========================================================================
        print("=" * 70)
        print("USER DATA DISCOVERY SERVICE")
        print("=" * 70)
        print()
        
        # 14. GET /v1/users/<id>/info - User info por User ID
        if users:
            test_user_id = users[0].get('userId')
            print(f"14. Probando GET /v1/users/<id>/info (GetUserInfoByUserId: {test_user_id})...")
            user_info = client.get_user_info_by_user_id(test_user_id)
            print(f"   [OK] User info obtenido")
            print(f"   - OS Login: {user_info.get('osLogin', 'N/A')}")
            print(f"   - Email: {user_info.get('email', 'N/A')}")
            test_results['get_user_info_by_user_id'] = True
            print()
        
        # ========================================================================
        # RECORDING CONTROL SERVICE
        # ========================================================================
        print("=" * 70)
        print("RECORDING CONTROL SERVICE")
        print("=" * 70)
        print()
        
        # 15. GET /v1/recordings - Lista de grabaciones
        print("15. Probando GET /v1/recordings (Lista de grabaciones)...")
        recordings_response = client.get_recordings(limit=10)
        recordings = recordings_response.get('data', [])
        print(f"   [OK] Grabaciones obtenidas: {len(recordings)}")
        print(f"   - Total: {recordings_response.get('total', 0)}")
        test_results['get_recordings'] = len(recordings) > 0
        if recordings:
            print(f"   - Primera grabacion: {recordings[0].get('recordingId', 'N/A')}")
            test_recording_id = recordings[0].get('recordingId')
        else:
            test_recording_id = None
        print()
        
        # 16. GET /v1/recordings/<id> - Grabaci?n por ID
        if test_recording_id:
            print(f"16. Probando GET /v1/recordings/<id> (Grabaci?n: {test_recording_id})...")
            recording_details = client.get_recording_by_id(test_recording_id)
            print(f"   [OK] Grabacion obtenida")
            print(f"   - Status: {recording_details.get('status', 'N/A')}")
            test_results['get_recording_by_id'] = True
            print()
        
        # 17. POST /v1/recordings/start - Iniciar grabaci?n
        if calls:
            test_call_id = calls[0].get('id')
            print(f"17. Probando POST /v1/recordings/start (Iniciar grabacion para call: {test_call_id})...")
            start_response = client.start_recording(call_id=test_call_id)
            new_recording_id = start_response.get('recordingId')
            print(f"   [OK] Grabaci?n iniciada")
            print(f"   - Recording ID: {new_recording_id}")
            print(f"   - Status: {start_response.get('status', 'N/A')}")
            test_results['start_recording'] = new_recording_id is not None
            print()
        
        # ========================================================================
        # COMPLIANCE RECORDING CONTROL SERVICE
        # ========================================================================
        print("=" * 70)
        print("COMPLIANCE RECORDING CONTROL SERVICE")
        print("=" * 70)
        print()
        
        # 18. GET /v1/compliance/recordings - Lista de grabaciones de compliance
        print("18. Probando GET /v1/compliance/recordings (Lista de grabaciones de compliance)...")
        compliance_recordings_response = client.get_compliance_recordings()
        compliance_recordings = compliance_recordings_response.get('data', [])
        print(f"   [OK] Grabaciones de compliance obtenidas: {len(compliance_recordings)}")
        test_results['get_compliance_recordings'] = len(compliance_recordings) > 0
        if compliance_recordings:
            print(f"   - Primera grabacion: {compliance_recordings[0].get('complianceType', 'N/A')}")
        print()
        
        # ========================================================================
        # PLAYBACK SERVICE
        # ========================================================================
        print("=" * 70)
        print("PLAYBACK SERVICE")
        print("=" * 70)
        print()
        
        # 19. GET /v1/playback/sessions - Lista de sesiones de reproduccion
        print("19. Probando GET /v1/playback/sessions (Lista de sesiones de reproducci?n)...")
        playback_sessions_response = client.get_playback_sessions()
        playback_sessions = playback_sessions_response.get('data', [])
        print(f"   [OK] Sesiones obtenidas: {len(playback_sessions)}")
        test_results['get_playback_sessions'] = len(playback_sessions) > 0
        if playback_sessions:
            print(f"   - Primera sesi?n: {playback_sessions[0].get('sessionId', 'N/A')}")
        print()
        
        # 20. POST /v1/playback/start - Iniciar reproducci?n
        if calls:
            test_call_id = calls[0].get('id')
            print(f"20. Probando POST /v1/playback/start (Iniciar reproduccion para call: {test_call_id})...")
            playback_start_response = client.start_playback(call_id=test_call_id)
            playback_session_id = playback_start_response.get('sessionId')
            print(f"   [OK] Reproducci?n iniciada")
            print(f"   - Session ID: {playback_session_id}")
            print(f"   - Status: {playback_start_response.get('status', 'N/A')}")
            test_results['start_playback'] = playback_session_id is not None
            print()
        
        # ========================================================================
        # ARCHIVING SERVICE
        # ========================================================================
        print("=" * 70)
        print("ARCHIVING SERVICE")
        print("=" * 70)
        print()
        
        # 21. GET /v1/archives - Lista de archivos archivados
        print("21. Probando GET /v1/archives (Lista de archivos archivados)...")
        archives_response = client.get_archives(limit=10)
        archives = archives_response.get('data', [])
        print(f"   [OK] Archivos obtenidos: {len(archives)}")
        print(f"   - Total: {archives_response.get('total', 0)}")
        test_results['get_archives'] = len(archives) > 0
        if archives:
            print(f"   - Primer archivo: {archives[0].get('archiveType', 'N/A')}")
            test_archive_id = archives[0].get('archiveId')
        else:
            test_archive_id = None
        print()
        
        # 22. POST /v1/archives - Crear archivo
        if calls:
            test_call_id = calls[0].get('id')
            print(f"22. Probando POST /v1/archives (Crear archivo para call: {test_call_id})...")
            create_archive_response = client.create_archive(call_id=test_call_id)
            new_archive_id = create_archive_response.get('archiveId')
            print(f"   [OK] Archivo creado")
            print(f"   - Archive ID: {new_archive_id}")
            test_results['create_archive'] = new_archive_id is not None
            print()
        
        # ========================================================================
        # EVENTS SERVICE
        # ========================================================================
        print("=" * 70)
        print("EVENTS SERVICE")
        print("=" * 70)
        print()
        
        # 23. GET /v1/events - Lista de eventos
        print("23. Probando GET /v1/events (Lista de eventos)...")
        events_response = client.get_events(limit=20)
        events = events_response.get('data', [])
        print(f"   [OK] Eventos obtenidos: {len(events)}")
        print(f"   - Total: {events_response.get('total', 0)}")
        
        # Persistir eventos en SingleStore
        if db and events:
            try:
                persisted_count = 0
                for event in events:
                    db.insert_event(event)
                    persisted_count += 1
                print(f"   [OK] {persisted_count} eventos persistidos en SingleStore")
                db.insert_api_request('/v1/events', 'GET', {'limit': 20}, events_response, 200)
            except Exception as e:
                print(f"   [WARNING] Error persistiendo eventos: {e}")
        
        test_results['get_events'] = len(events) > 0
        if events:
            print(f"   - Primer evento: {events[0].get('eventType', 'N/A')} ({events[0].get('severity', 'N/A')})")
            test_event_id = events[0].get('eventId')
        else:
            test_event_id = None
        print()
        
        # 24. GET /v1/events/<id> - Evento por ID
        if test_event_id:
            print(f"24. Probando GET /v1/events/<id> (Evento: {test_event_id})...")
            event_details = client.get_event_by_id(test_event_id)
            print(f"   [OK] Evento obtenido")
            print(f"   - Tipo: {event_details.get('eventType', 'N/A')}")
            print(f"   - Severidad: {event_details.get('severity', 'N/A')}")
            test_results['get_event_by_id'] = True
            print()
        
        # 25. POST /v1/events/subscribe - Suscribir a eventos
        if users:
            test_os_login = users[0].get('osLogin')
            print(f"25. Probando POST /v1/events/subscribe (Suscribir eventos para: {test_os_login})...")
            subscribe_response = client.subscribe_events(os_login=test_os_login, event_types=['CallStarted', 'CallEnded'])
            subscription_id = subscribe_response.get('subscriptionId')
            print(f"   [OK] Suscripci?n creada")
            print(f"   - Subscription ID: {subscription_id}")
            test_results['subscribe_events'] = subscription_id is not None
            print()
        
        # Resumen final
        print("=" * 70)
        print("RESUMEN DE PRUEBAS")
        print("=" * 70)
        print()
        
        all_passed = all(test_results.values())
        
        for test_name, result in test_results.items():
            status = "[OK]" if result else "[ERROR]"
            print(f"  {status} {test_name}: {'PASO' if result else 'FALLO'}")
        
        print()
        print("=" * 70)
        if all_passed:
            print("[OK] TODAS LAS PRUEBAS PASARON EXITOSAMENTE!")
        else:
            print("[ERROR] ALGUNAS PRUEBAS FALLARON")
        print("=" * 70)
        print()
        
        print("Endpoints REST probados:")
        print("  AUTENTICACI?N:")
        print("    1. GET  /health - Health check")
        print("    2. POST /oauth/token - OAuth2 Authentication")
        print("  CALL DISCOVERY SERVICE:")
        print("    3. GET  /v1/calls - Lista de llamadas")
        print("    4. GET  /v1/calls/<id> - Detalles de llamada (GetCallInfo)")
        print("    5. GET  /v1/calls/search - B?squeda de llamadas")
        print("    6. GET  /v1/interactions - Lista de interacciones")
        print("    7. GET  /v1/interactions?osLogin=... - Filtrar por OS Login")
        print("    8. GET  /v1/interactions?externalCallId=... - Filtrar por External Call ID")
        print("    9. GET  /v1/interactions/byComplete?completeId=... - Por Complete ID")
        print("    10. GET /v1/interactions/<id> - Detalles de interaccion")
        print("    11. GET /v1/interactions/<id>/businessData - Business Data")
        print("    12. GET /v1/interactions/<id>/userInfo - User Info")
        print("    13. GET /v1/interactions/<id>/completeId - Complete ID")
        print("  LOGIN SERVICE:")
        print("    14. POST /v1/login - Login de usuario (ClientLogin)")
        print("  USER ADMINISTRATION SERVICE:")
        print("    15. GET  /v1/users - Lista de usuarios")
        print("    16. GET  /v1/users/<id> - Usuario por ID")
        print("    17. GET  /v1/groups - Lista de grupos")
        print("    18. GET  /v1/profiles - Lista de perfiles")
        print("  USER DATA DISCOVERY SERVICE:")
        print("    19. GET  /v1/users/<id>/info - User info por User ID")
        print("  RECORDING CONTROL SERVICE:")
        print("    20. GET  /v1/recordings - Lista de grabaciones")
        print("    21. GET  /v1/recordings/<id> - Grabaci?n por ID")
        print("    22. POST /v1/recordings/start - Iniciar grabacion")
        print("  COMPLIANCE RECORDING SERVICE:")
        print("    23. GET  /v1/compliance/recordings - Lista de grabaciones de compliance")
        print("  PLAYBACK SERVICE:")
        print("    24. GET  /v1/playback/sessions - Lista de sesiones de reproducci?n")
        print("    25. POST /v1/playback/start - Iniciar reproduccion")
        print("  ARCHIVING SERVICE:")
        print("    26. GET  /v1/archives - Lista de archivos archivados")
        print("    27. POST /v1/archives - Crear archivo")
        print("  EVENTS SERVICE:")
        print("    28. GET  /v1/events - Lista de eventos")
        print("    29. GET  /v1/events/<id> - Evento por ID")
        print("    30. POST /v1/events/subscribe - Suscribir a eventos")
        print()
        print("Endpoints SOAP disponibles (todos los servicios):")
        print("  - POST /NICEConnectAPI/<service>.svc - Endpoints SOAP genericos")
        print("  - GET  /NICEConnectAPI/<service>.svc?wsdl - WSDL de cada servicio")
        print()
        
        # Cerrar conexion a SingleStore
        if db:
            try:
                db.disconnect()
                print("[OK] Conexion a SingleStore cerrada")
            except Exception as e:
                print(f"[WARNING] Error cerrando conexion a SingleStore: {e}")
        
        return all_passed
        
    except FileNotFoundError as e:
        print(f"[ERROR] Error: Archivo no encontrado: {e}")
        print("  Asegurate de que el archivo de configuracion existe en:")
        print(f"  {config_path}")
        return False
    except ValueError as e:
        print(f"[ERROR] Error de autenticacion o configuracion: {e}")
        print("  Verifica que:")
        print("  1. El servidor mock esta corriendo en http://localhost:5000")
        print("  2. Las credenciales en connectapi_config_mock.json sean correctas")
        print("  3. El servidor mock tenga las credenciales 'test_client' / 'test_secret' configuradas")
        return False
    except ConnectionError as e:
        print(f"[ERROR] Error de conexion: {e}")
        print("  Asegurate de que el servidor mock esta corriendo:")
        print("  python connectapi_mock_server/app.py")
        return False
    except Exception as e:
        print(f"[ERROR] Error inesperado: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description='Script de prueba para todos los endpoints de ConnectAPI',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos de uso:
  python test_connectapi_endpoints.py                    # Sin persistencia en DB
  python test_connectapi_endpoints.py --persist-db        # Con persistencia en SingleStore DB
  python test_connectapi_endpoints.py --no-persist-db     # Sin persistencia (explicito)
        """
    )
    parser.add_argument(
        '--persist-db',
        action='store_true',
        help='Habilita la persistencia de datos en SingleStore DB (requiere configuracion de conexion)'
    )
    parser.add_argument(
        '--no-persist-db',
        action='store_true',
        help='Deshabilita explicitamente la persistencia en SingleStore DB (por defecto)'
    )
    
    args = parser.parse_args()
    
    # Determinar si se debe persistir en DB
    # --persist-db tiene prioridad sobre --no-persist-db
    persist_to_db = args.persist_db and not args.no_persist_db
    
    success = test_authentication_and_audio_consumption(persist_to_db=persist_to_db)
    sys.exit(0 if success else 1)

