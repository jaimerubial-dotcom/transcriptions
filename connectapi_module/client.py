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
            start_date: Fecha de inicio para filtrar (default: día anterior)
            end_date: Fecha de fin para filtrar (default: fin del día anterior)
            limit: Número máximo de resultados
            offset: Offset para paginación
            **filters: Filtros adicionales específicos del API
            
        Returns:
            Dict: Respuesta con la lista de llamadas
        """
        # Si no se proporcionan fechas, usar el día anterior por defecto
        if start_date is None:
            yesterday = datetime.now() - timedelta(days=1)
            start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
        
        if end_date is None:
            yesterday = datetime.now() - timedelta(days=1)
            end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # Preparar parámetros
        params = {
            'startDate': start_date.isoformat(),
            'endDate': end_date.isoformat()
        }
        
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
        return self.get_calls(limit=limit)
    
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
        **filters
    ) -> Dict:
        """
        Obtiene una lista de interacciones (llamadas, chats, emails, etc.)
        
        Args:
            start_date: Fecha de inicio
            end_date: Fecha de fin
            limit: Número máximo de resultados
            **filters: Filtros adicionales
            
        Returns:
            Dict: Respuesta con la lista de interacciones
        """
        if start_date is None:
            yesterday = datetime.now() - timedelta(days=1)
            start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
        
        if end_date is None:
            yesterday = datetime.now() - timedelta(days=1)
            end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        params = {
            'startDate': start_date.isoformat(),
            'endDate': end_date.isoformat()
        }
        
        if limit is not None:
            params['limit'] = limit
        
        params.update(filters)
        
        return self._make_request('GET', 'interactions', params=params)
    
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

