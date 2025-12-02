"""
Cliente principal para interactuar con ConnectAPI
Proporciona métodos para consultar llamadas, transcripciones y otros recursos
"""

import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from .config import ConnectAPIConfig, load_config
from .auth import ConnectAPIAuth


class ConnectAPIClient:
    """Cliente para interactuar con la API de Nice ConnectAPI"""
    
    def __init__(self, config: Optional[ConnectAPIConfig] = None, config_path: Optional[str] = None):
        """
        Inicializa el cliente ConnectAPI
        
        Args:
            config: Instancia de ConnectAPIConfig (opcional)
            config_path: Ruta al archivo de configuración (opcional, si no se proporciona config)
        """
        if config is None:
            config = load_config(config_path)
        
        self.config = config
        self.auth = ConnectAPIAuth(config)
        self.base_url = config.base_url
        self.api_version = config.api_version
    
    def _make_request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        data: Optional[Dict] = None,
        json_data: Optional[Dict] = None
    ) -> Dict:
        """
        Realiza una petición HTTP al API
        
        Args:
            method: Método HTTP (GET, POST, PUT, DELETE)
            endpoint: Endpoint del API (sin la URL base)
            params: Parámetros de query string
            data: Datos para el body (form-encoded)
            json_data: Datos JSON para el body
            
        Returns:
            Dict: Respuesta JSON del API
        """
        # Construir URL completa
        if endpoint.startswith('/'):
            endpoint = endpoint[1:]
        
        url = f"{self.base_url}/{self.api_version}/{endpoint}"
        
        # Obtener headers de autenticación
        headers = self.auth.get_auth_headers()
        
        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                data=data,
                json=json_data,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl
            )
            
            response.raise_for_status()
            
            # Intentar parsear como JSON
            try:
                return response.json()
            except ValueError:
                # Si no es JSON, retornar el texto
                return {"content": response.text, "status_code": response.status_code}
                
        except requests.exceptions.HTTPError as e:
            error_msg = f"Error HTTP {e.response.status_code}"
            try:
                error_detail = e.response.json()
                error_msg += f": {error_detail}"
            except:
                error_msg += f": {e.response.text}"
            raise ValueError(error_msg)
        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Error de conexión: {str(e)}")
    
    def get_calls(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        **filters
    ) -> Dict:
        """
        Obtiene una lista de llamadas
        
        Args:
            start_date: Fecha de inicio para filtrar (None = sin filtro, devuelve todas)
            end_date: Fecha de fin para filtrar (None = sin filtro, devuelve todas)
            limit: Número máximo de resultados
            offset: Offset para paginación
            **filters: Filtros adicionales específicos del API
            
        Returns:
            Dict: Respuesta con la lista de llamadas
        """
        # Preparar parámetros (solo incluir fechas si se especifican)
        params = {}
        
        if start_date is not None:
            params['startDate'] = start_date.isoformat()
        
        if end_date is not None:
            params['endDate'] = end_date.isoformat()
        
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        
        # Agregar filtros adicionales
        params.update(filters)
        
        return self._make_request('GET', 'calls', params=params)
    
    def get_calls_yesterday(self, limit: Optional[int] = None) -> Dict:
        """
        Obtiene todas las llamadas del día anterior
        
        Args:
            limit: Número máximo de resultados (opcional)
            
        Returns:
            Dict: Respuesta con la lista de llamadas del día anterior
        """
        yesterday = datetime.now() - timedelta(days=1)
        start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
        end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        return self.get_calls(start_date=start_date, end_date=end_date, limit=limit)
    
    def get_call_by_id(self, call_id: str) -> Dict:
        """
        Obtiene los detalles de una llamada específica
        
        Args:
            call_id: ID de la llamada
            
        Returns:
            Dict: Detalles de la llamada
        """
        return self._make_request('GET', f'calls/{call_id}')
    
    def get_call_transcript(self, call_id: str) -> Dict:
        """
        Obtiene la transcripción de una llamada
        
        Args:
            call_id: ID de la llamada
            
        Returns:
            Dict: Transcripción de la llamada
        """
        return self._make_request('GET', f'calls/{call_id}/transcript')
    
    def get_call_recording(self, call_id: str, format: str = 'mp3') -> bytes:
        """
        Obtiene la grabación de audio de una llamada
        
        Args:
            call_id: ID de la llamada
            format: Formato del audio (mp3, wav, etc.)
            
        Returns:
            bytes: Datos binarios del archivo de audio
        """
        endpoint = f'calls/{call_id}/recording'
        params = {'format': format} if format else None
        
        url = f"{self.base_url}/{self.api_version}/{endpoint}"
        headers = self.auth.get_auth_headers()
        
        response = requests.get(
            url,
            headers=headers,
            params=params,
            timeout=self.config.timeout,
            verify=self.config.verify_ssl
        )
        response.raise_for_status()
        
        return response.content
    
    def download_call_recording(
        self,
        call_id: str,
        output_path: str,
        format: str = 'mp3'
    ) -> str:
        """
        Descarga la grabación de una llamada a un archivo
        
        Args:
            call_id: ID de la llamada
            output_path: Ruta donde guardar el archivo
            format: Formato del audio
            
        Returns:
            str: Ruta del archivo guardado
        """
        audio_data = self.get_call_recording(call_id, format)
        
        with open(output_path, 'wb') as f:
            f.write(audio_data)
        
        return output_path
    
    def get_interactions(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        os_login: Optional[str] = None,
        external_call_id: Optional[str] = None,
        business_data: Optional[str] = None,
        **filters
    ) -> Dict:
        """
        Obtiene una lista de interacciones (llamadas, chats, emails, etc.)
        Equivalente a GetInteractionListByOsLogin, GetInteractionListByExternalCallId, etc.
        
        Args:
            start_date: Fecha de inicio (None = sin filtro, devuelve todas)
            end_date: Fecha de fin (None = sin filtro, devuelve todas)
            limit: Número máximo de resultados
            offset: Offset para paginación
            os_login: Filtrar por OS Login (equivalente a GetInteractionListByOsLogin)
            external_call_id: Filtrar por External Call ID (equivalente a GetInteractionListByExternalCallId)
            business_data: Filtrar por Business Data (equivalente a GetInteractionListByBusinessData)
            **filters: Filtros adicionales
            
        Returns:
            Dict: Respuesta con la lista de interacciones
        """
        # Preparar parámetros (solo incluir fechas si se especifican)
        params = {}
        
        if start_date is not None:
            params['startDate'] = start_date.isoformat()
        
        if end_date is not None:
            params['endDate'] = end_date.isoformat()
        
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        
        if os_login is not None:
            params['osLogin'] = os_login
        
        if external_call_id is not None:
            params['externalCallId'] = external_call_id
        
        if business_data is not None:
            params['businessData'] = business_data
        
        params.update(filters)
        
        return self._make_request('GET', 'interactions', params=params)
    
    def get_interaction_by_id(self, interaction_id: str) -> Dict:
        """
        Obtiene los detalles de una interacción específica
        
        Args:
            interaction_id: ID de la interacción
            
        Returns:
            Dict: Detalles de la interacción
        """
        return self._make_request('GET', f'interactions/{interaction_id}')
    
    def get_business_data_by_interaction_id(self, interaction_id: str) -> Dict:
        """
        Obtiene los business data de una interacción
        Equivalente a GetBusinessDataByInteractionId
        
        Args:
            interaction_id: ID de la interacción
            
        Returns:
            Dict: Business data de la interacción
        """
        return self._make_request('GET', f'interactions/{interaction_id}/businessData')
    
    def get_user_info_by_interaction(self, interaction_id: str) -> Dict:
        """
        Obtiene información del usuario de una interacción
        Equivalente a GetUserInfoByInteraction
        
        Args:
            interaction_id: ID de la interacción
            
        Returns:
            Dict: Información del usuario
        """
        return self._make_request('GET', f'interactions/{interaction_id}/userInfo')
    
    def get_complete_id_by_interaction_id(self, interaction_id: str) -> Dict:
        """
        Obtiene el Complete ID de una interacción
        Equivalente a GetCompleteIdByInteractionId
        
        Args:
            interaction_id: ID de la interacción
            
        Returns:
            Dict: Complete ID de la interacción
        """
        return self._make_request('GET', f'interactions/{interaction_id}/completeId')
    
    def get_interactions_by_complete(
        self,
        complete_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None
    ) -> Dict:
        """
        Obtiene interacciones por Complete ID
        Equivalente a GetInteractionListByComplete
        
        Args:
            complete_id: Complete ID para filtrar (requerido)
            start_date: Fecha de inicio (opcional)
            end_date: Fecha de fin (opcional)
            limit: Número máximo de resultados
            offset: Offset para paginación
            
        Returns:
            Dict: Respuesta con la lista de interacciones
        """
        params = {'completeId': complete_id}
        
        if start_date is not None:
            params['startDate'] = start_date.isoformat()
        
        if end_date is not None:
            params['endDate'] = end_date.isoformat()
        
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        
        return self._make_request('GET', 'interactions/byComplete', params=params)
    
    # ========================================================================
    # Login Service
    # ========================================================================
    
    def login(self, username: str, password: str, domain: Optional[str] = None) -> Dict:
        """
        Login de usuario (equivalente a ClientLogin)
        
        Args:
            username: Nombre de usuario / OS Login
            password: Contraseña
            domain: Dominio (opcional)
            
        Returns:
            Dict: Respuesta con loginToken y información de usuario
        """
        data = {'username': username, 'password': password}
        if domain:
            data['domain'] = domain
        return self._make_request('POST', 'login', json_data=data)
    
    # ========================================================================
    # User Administration Service
    # ========================================================================
    
    def get_users(self, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict:
        """Obtiene lista de usuarios"""
        params = {}
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        return self._make_request('GET', 'users', params=params)
    
    def get_user_by_id(self, user_id: str) -> Dict:
        """Obtiene un usuario por ID"""
        return self._make_request('GET', f'users/{user_id}')
    
    def get_groups(self) -> Dict:
        """Obtiene lista de grupos"""
        return self._make_request('GET', 'groups')
    
    def get_group_by_id(self, group_id: str) -> Dict:
        """Obtiene un grupo por ID"""
        return self._make_request('GET', f'groups/{group_id}')
    
    def get_profiles(self) -> Dict:
        """Obtiene lista de perfiles"""
        return self._make_request('GET', 'profiles')
    
    def get_profile_by_id(self, profile_id: str) -> Dict:
        """Obtiene un perfil por ID"""
        return self._make_request('GET', f'profiles/{profile_id}')
    
    # ========================================================================
    # User Data Discovery Service
    # ========================================================================
    
    def get_user_info_by_user_id(self, user_id: str) -> Dict:
        """
        Obtiene información de usuario por User ID
        Equivalente a GetUserInfoByUserId
        """
        return self._make_request('GET', f'users/{user_id}/info')
    
    # ========================================================================
    # Recording Control Service
    # ========================================================================
    
    def get_recordings(self, call_id: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict:
        """Obtiene lista de grabaciones"""
        params = {}
        if call_id:
            params['callId'] = call_id
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        return self._make_request('GET', 'recordings', params=params)
    
    def get_recording_by_id(self, recording_id: str) -> Dict:
        """Obtiene una grabación por ID"""
        return self._make_request('GET', f'recordings/{recording_id}')
    
    def start_recording(self, os_login: Optional[str] = None, agent_id: Optional[str] = None, call_id: Optional[str] = None) -> Dict:
        """Inicia una grabación"""
        data = {}
        if os_login:
            data['osLogin'] = os_login
        if agent_id:
            data['agentId'] = agent_id
        if call_id:
            data['callId'] = call_id
        return self._make_request('POST', 'recordings/start', json_data=data)
    
    def stop_recording(self, recording_id: str) -> Dict:
        """Detiene una grabación"""
        return self._make_request('POST', f'recordings/{recording_id}/stop')
    
    # ========================================================================
    # Compliance Recording Control Service
    # ========================================================================
    
    def get_compliance_recordings(self, compliance_type: Optional[str] = None) -> Dict:
        """Obtiene lista de grabaciones de compliance"""
        params = {}
        if compliance_type:
            params['type'] = compliance_type
        return self._make_request('GET', 'compliance/recordings', params=params)
    
    def get_compliance_recording_by_id(self, recording_id: str) -> Dict:
        """Obtiene una grabación de compliance por ID"""
        return self._make_request('GET', f'compliance/recordings/{recording_id}')
    
    # ========================================================================
    # Playback Service
    # ========================================================================
    
    def get_playback_sessions(self, call_id: Optional[str] = None) -> Dict:
        """Obtiene lista de sesiones de reproducción"""
        params = {}
        if call_id:
            params['callId'] = call_id
        return self._make_request('GET', 'playback/sessions', params=params)
    
    def get_playback_session_by_id(self, session_id: str) -> Dict:
        """Obtiene una sesión de reproducción por ID"""
        return self._make_request('GET', f'playback/sessions/{session_id}')
    
    def start_playback(self, call_id: Optional[str] = None, interaction_id: Optional[str] = None) -> Dict:
        """Inicia una sesión de reproducción"""
        data = {}
        if call_id:
            data['callId'] = call_id
        if interaction_id:
            data['interactionId'] = interaction_id
        return self._make_request('POST', 'playback/start', json_data=data)
    
    def stop_playback(self, session_id: str) -> Dict:
        """Detiene una sesión de reproducción"""
        return self._make_request('POST', f'playback/sessions/{session_id}/stop')
    
    # ========================================================================
    # Archiving Service
    # ========================================================================
    
    def get_archives(self, archive_type: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict:
        """Obtiene lista de archivos archivados"""
        params = {}
        if archive_type:
            params['type'] = archive_type
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        return self._make_request('GET', 'archives', params=params)
    
    def get_archive_by_id(self, archive_id: str) -> Dict:
        """Obtiene un archivo archivado por ID"""
        return self._make_request('GET', f'archives/{archive_id}')
    
    def create_archive(self, call_id: str, archive_type: str = 'Call') -> Dict:
        """Crea un archivo archivado"""
        data = {'callId': call_id, 'archiveType': archive_type}
        return self._make_request('POST', 'archives', json_data=data)
    
    def restore_archive(self, archive_id: str) -> Dict:
        """Restaura un archivo archivado"""
        return self._make_request('POST', f'archives/{archive_id}/restore')
    
    # ========================================================================
    # Events Service
    # ========================================================================
    
    def get_events(self, event_type: Optional[str] = None, severity: Optional[str] = None, limit: Optional[int] = None, offset: Optional[int] = None) -> Dict:
        """Obtiene lista de eventos"""
        params = {}
        if event_type:
            params['type'] = event_type
        if severity:
            params['severity'] = severity
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset
        return self._make_request('GET', 'events', params=params)
    
    def get_event_by_id(self, event_id: str) -> Dict:
        """Obtiene un evento por ID"""
        return self._make_request('GET', f'events/{event_id}')
    
    def subscribe_events(self, os_login: str, event_types: Optional[List[str]] = None) -> Dict:
        """Suscribe a eventos"""
        data = {'osLogin': os_login}
        if event_types:
            data['eventTypes'] = event_types
        return self._make_request('POST', 'events/subscribe', json_data=data)
    
    def search_calls(
        self,
        query: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict:
        """
        Busca llamadas por texto (en transcripciones, etc.)
        
        Args:
            query: Texto a buscar
            start_date: Fecha de inicio
            end_date: Fecha de fin
            
        Returns:
            Dict: Resultados de la búsqueda
        """
        params = {'q': query}
        
        if start_date:
            params['startDate'] = start_date.isoformat()
        if end_date:
            params['endDate'] = end_date.isoformat()
        
        return self._make_request('GET', 'calls/search', params=params)


