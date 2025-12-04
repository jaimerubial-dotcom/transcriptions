"""
Configuración del módulo ConnectAPI
Carga las credenciales y configuración del servidor desde el archivo de configuración central
"""

import json
import os
from typing import Dict, Optional
from pathlib import Path

# Importar configuración central
try:
    import sys
    from pathlib import Path as PathLib
    # Agregar el directorio raíz al path si es necesario
    root_dir = PathLib(__file__).parent.parent.parent
    if str(root_dir) not in sys.path:
        sys.path.insert(0, str(root_dir))
    from config import get_config
    _USE_CENTRAL_CONFIG = True
except ImportError:
    _USE_CENTRAL_CONFIG = False


class ConnectAPIConfig:
    """Clase para manejar la configuración de ConnectAPI"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Inicializa la configuración desde el archivo de configuración central o un archivo JSON específico
        
        Args:
            config_path: Ruta al archivo de configuración. 
                        Si es None, usa la configuración central (config.json)
        """
        # Normalizar config_path: si es None o la cadena "None", tratarlo como None
        if config_path is None or (isinstance(config_path, str) and config_path.lower() == 'none'):
            config_path = None
        
        # Si se usa configuración central y no se especifica un path, usar la central
        if _USE_CENTRAL_CONFIG and config_path is None:
            try:
                central_config = get_config()
                # Detectar si debemos usar mock: verificar variable de entorno primero
                use_mock = os.getenv('USE_MOCK_SERVER', 'false').lower() == 'true'
                
                self.config = central_config.get_connectapi_config_dict(use_mock=use_mock)
                self.config_path = central_config.config_path
                return
            except Exception as e:
                # Si falla, intentar con archivo local
                import warnings
                warnings.warn(f"No se pudo cargar configuración central: {e}. Usando fallback a archivo local.")
        
        # Fallback a archivo local si no hay configuración central o se especifica un path
        if config_path is None:
            # Buscar en el directorio del módulo o directorio actual
            module_dir = Path(__file__).parent
            config_path = module_dir / "connectapi_config.json"
            if not config_path.exists():
                config_path = Path.cwd() / "connectapi_config.json"
        
        self.config_path = Path(config_path)
        self.config = self._load_config()
    
    def _load_config(self) -> Dict:
        """Carga la configuración desde el archivo JSON"""
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Archivo de configuración no encontrado: {self.config_path}\n"
                f"Por favor, crea el archivo 'connectapi_config.json' con la siguiente estructura:\n"
                f"{json.dumps(self._get_default_config(), indent=2)}"
            )
        
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Validar campos requeridos
        required_fields = ['base_url', 'client_id', 'client_secret']
        missing_fields = [field for field in required_fields if field not in config]
        
        if missing_fields:
            raise ValueError(
                f"Campos requeridos faltantes en la configuración: {', '.join(missing_fields)}"
            )
        
        return config
    
    def _get_default_config(self) -> Dict:
        """Retorna la estructura por defecto del archivo de configuración"""
        return {
            "base_url": "https://api.nice.com/connectapi",
            "client_id": "your_client_id_here",
            "client_secret": "your_client_secret_here",
            "token_url": "/oauth/token",
            "api_version": "v1",
            "timeout": 30,
            "verify_ssl": True,
            "singlestore": {
                "host": "localhost",
                "port": 3306,
                "user": "root",
                "password": "",
                "database": "connectapi"
            }
        }
    
    @property
    def base_url(self) -> str:
        """URL base del servidor ConnectAPI"""
        return self.config.get('base_url', '').rstrip('/')
    
    @property
    def client_id(self) -> str:
        """Client ID para autenticación OAuth2"""
        return self.config.get('client_id', '')
    
    @property
    def client_secret(self) -> str:
        """Client Secret para autenticación OAuth2"""
        return self.config.get('client_secret', '')
    
    @property
    def token_url(self) -> str:
        """URL para obtener el token de acceso"""
        token_path = self.config.get('token_url', '/oauth/token')
        if token_path.startswith('/'):
            return f"{self.base_url}{token_path}"
        return token_path
    
    @property
    def api_version(self) -> str:
        """Versión de la API"""
        return self.config.get('api_version', 'v1')
    
    @property
    def timeout(self) -> int:
        """Timeout para las peticiones HTTP en segundos"""
        return self.config.get('timeout', 30)
    
    @property
    def verify_ssl(self) -> bool:
        """Si se debe verificar el certificado SSL"""
        return self.config.get('verify_ssl', True)
    
    @property
    def singlestore(self) -> Dict:
        """Configuración de SingleStore"""
        return self.config.get('singlestore', {})
    
    @property
    def singlestore_host(self) -> str:
        """Host de SingleStore"""
        return self.singlestore.get('host', 'localhost')
    
    @property
    def singlestore_port(self) -> int:
        """Puerto de SingleStore"""
        return self.singlestore.get('port', 3306)
    
    @property
    def singlestore_user(self) -> str:
        """Usuario de SingleStore"""
        return self.singlestore.get('user', 'root')
    
    @property
    def singlestore_password(self) -> str:
        """Contraseña de SingleStore"""
        return self.singlestore.get('password', '')
    
    @property
    def singlestore_database(self) -> str:
        """Esquema/base de datos de SingleStore"""
        return self.singlestore.get('database', 'connectapi')


def load_config(config_path: Optional[str] = None) -> ConnectAPIConfig:
    """
    Función helper para cargar la configuración
    
    Args:
        config_path: Ruta al archivo de configuración
        
    Returns:
        ConnectAPIConfig: Instancia de configuración cargada
    """
    return ConnectAPIConfig(config_path)


