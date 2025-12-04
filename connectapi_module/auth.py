"""
Módulo de autenticación para ConnectAPI
Maneja la obtención y renovación de tokens OAuth2
"""

import time
import requests
from typing import Optional, Dict
from .config import ConnectAPIConfig


class ConnectAPIAuth:
    """Clase para manejar la autenticación con ConnectAPI"""
    
    def __init__(self, config: ConnectAPIConfig):
        """
        Inicializa el manejador de autenticación
        
        Args:
            config: Instancia de ConnectAPIConfig con las credenciales
        """
        self.config = config
        self._access_token: Optional[str] = None
        self._token_expires_at: Optional[float] = None
        self._token_type: str = "Bearer"
    
    def get_access_token(self, force_refresh: bool = False) -> str:
        """
        Obtiene un token de acceso válido
        
        Args:
            force_refresh: Si es True, fuerza la renovación del token
            
        Returns:
            str: Token de acceso
        """
        # Si tenemos un token válido y no se fuerza la renovación, retornarlo
        if not force_refresh and self._is_token_valid():
            return self._access_token
        
        # Obtener nuevo token
        token_data = self._request_token()
        self._access_token = token_data.get('access_token')
        expires_in = token_data.get('expires_in', 3600)  # Default 1 hora
        
        # Calcular tiempo de expiración
        self._access_token = token_data.get('access_token')
        self._token_type = token_data.get('token_type', 'Bearer')
        self._token_expires_at = time.time() + expires_in - 60  # 60 segundos de margen
        
        if not self._access_token:
            raise ValueError("No se pudo obtener el token de acceso")
        
        return self._access_token
    
    def _is_token_valid(self) -> bool:
        """Verifica si el token actual es válido"""
        if not self._access_token or not self._token_expires_at:
            return False
        return time.time() < self._token_expires_at
    
    def _request_token(self) -> Dict:
        """
        Solicita un nuevo token al servidor
        
        Returns:
            Dict: Datos del token incluyendo access_token, token_type, expires_in
        """
        url = self.config.token_url
        
        # Preparar datos para OAuth2 client credentials flow
        data = {
            'grant_type': 'client_credentials',
            'client_id': self.config.client_id,
            'client_secret': self.config.client_secret
        }
        
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Accept': 'application/json'
        }
        
        try:
            response = requests.post(
                url,
                data=data,
                headers=headers,
                timeout=self.config.timeout,
                verify=self.config.verify_ssl
            )
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise ValueError(
                    "Error de autenticación: Credenciales inválidas. "
                    "Verifica client_id y client_secret en la configuración."
                )
            raise ValueError(f"Error al obtener token: {e.response.status_code} - {e.response.text}")
        except requests.exceptions.RequestException as e:
            raise ConnectionError(f"Error de conexión al obtener token: {str(e)}")
    
    def get_auth_headers(self) -> Dict[str, str]:
        """
        Obtiene los headers de autenticación para las peticiones
        
        Returns:
            Dict: Headers con el token de autorización
        """
        token = self.get_access_token()
        return {
            'Authorization': f'{self._token_type} {token}',
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }
    
    def invalidate_token(self):
        """Invalida el token actual, forzando una renovación en la próxima petición"""
        self._access_token = None
        self._token_expires_at = None



