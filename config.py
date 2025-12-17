"""
Configuración central del sistema
Carga todas las configuraciones desde un único archivo JSON centralizado
Incluye: conexiones externas, rutas, modelos, y variables de entorno
Desencripta automáticamente valores encriptados (prefijo ENCRYPTED:)
"""

import json
import os
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path

# Cargar variables de entorno desde .env si existe
try:
    from dotenv import load_dotenv
    # Buscar .env en el directorio raíz del proyecto
    root_dir = Path(__file__).parent
    env_path = root_dir / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"[CONFIG] Loaded .env from: {env_path}")
    else:
        # Intentar en el directorio actual
        env_path = Path.cwd() / ".env"
        if env_path.exists():
            load_dotenv(env_path)
            print(f"[CONFIG] Loaded .env from: {env_path}")
        else:
            print(f"[CONFIG] No .env file found")
except ImportError:
    print("[CONFIG] python-dotenv not available, .env file will not be loaded")

# Importar utilidades de encriptación
try:
    from crypto_utils import CryptoManager
    _CRYPTO_AVAILABLE = True
except ImportError:
    _CRYPTO_AVAILABLE = False
    import warnings
    warnings.warn("crypto_utils no disponible. Los valores encriptados no se desencriptarán.")


class Config:
    """Clase central para manejar toda la configuración del sistema"""
    
    _instance = None
    _config = None
    
    def __new__(cls, config_path: Optional[str] = None, force_reload: bool = False):
        """Singleton pattern para asegurar una única instancia de configuración"""
        if force_reload or cls._instance is None:
            if force_reload and cls._instance is not None:
                print(f"[CONFIG] Force reload requested, resetting singleton instance")
            cls._instance = super(Config, cls).__new__(cls)
            cls._instance._initialize(config_path)
        return cls._instance
    
    def _initialize(self, config_path: Optional[str] = None):
        """Inicializa la configuración desde el archivo JSON"""
        if config_path is None:
            # Buscar config.json en el directorio raíz del proyecto
            root_dir = Path(__file__).parent
            config_path = root_dir / "config.json"
            if not config_path.exists():
                # Intentar en el directorio actual
                config_path = Path.cwd() / "config.json"
        
        self.config_path = Path(config_path)
        print(f"[CONFIG] Initializing config from: {self.config_path}")
        print(f"[CONFIG] Config file exists: {self.config_path.exists()}")
        self._config = self._load_config()
        
        # Debug: Verificar inmediatamente después de cargar
        print(f"[CONFIG] After _load_config, _config keys: {list(self._config.keys())}")
        if 'vllm' in self._config:
            print(f"[CONFIG] vllm found in _config after load: {self._config.get('vllm')}")
        else:
            print(f"[CONFIG] WARNING: vllm NOT found in _config after load!")
        
        # Calcular rutas absolutas basadas en root_directory
        self._calculate_paths()
    
    def _load_config(self) -> Dict:
        """
        Carga la configuración desde el archivo JSON
        Desencripta automáticamente valores con prefijo ENCRYPTED:
        """
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Archivo de configuración no encontrado: {self.config_path}\n"
                f"Por favor, crea el archivo 'config.json' en el directorio raíz del proyecto."
            )
        
        print(f"[CONFIG] Loading config from: {self.config_path}")
        with open(self.config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        # Debug: Verificar si vllm está en el JSON cargado
        if 'vllm' in config:
            print(f"[CONFIG] vllm section found in loaded JSON: {config.get('vllm', {})}")
        else:
            print(f"[CONFIG] WARNING: vllm section NOT found in loaded JSON")
            print(f"[CONFIG] Available top-level keys: {list(config.keys())}")
        
        # Desencriptar valores sensibles automáticamente
        if _CRYPTO_AVAILABLE:
            config = self._decrypt_config_values(config)
        
        return config
    
    def _decrypt_config_values(self, config: Dict) -> Dict:
        """
        Desencripta valores encriptados en la configuración recursivamente
        
        Args:
            config: Diccionario de configuración
            
        Returns:
            Dict: Configuración con valores desencriptados
        """
        decrypted = {}
        for key, value in config.items():
            if isinstance(value, dict):
                # Caso especial: mock_server.credentials es un dict de client_id: client_secret
                if key == 'credentials':
                    decrypted_creds = {}
                    for cred_key, cred_value in value.items():
                        if isinstance(cred_value, str) and cred_value.startswith('ENCRYPTED:'):
                            try:
                                decrypted_creds[cred_key] = CryptoManager.decrypt(cred_value)
                            except Exception as e:
                                import warnings
                                warnings.warn(f"No se pudo desencriptar credentials['{cred_key}']: {e}. Usando valor encriptado.")
                                decrypted_creds[cred_key] = cred_value
                        else:
                            decrypted_creds[cred_key] = cred_value
                    decrypted[key] = decrypted_creds
                else:
                    # Recursión para diccionarios anidados
                    decrypted[key] = self._decrypt_config_values(value)
            elif isinstance(value, str) and value.startswith('ENCRYPTED:'):
                # Desencriptar valor
                try:
                    decrypted[key] = CryptoManager.decrypt(value)
                except Exception as e:
                    import warnings
                    warnings.warn(f"No se pudo desencriptar {key}: {e}. Usando valor encriptado.")
                    decrypted[key] = value
            else:
                decrypted[key] = value
        
        return decrypted
    
    def _calculate_paths(self):
        """Calcula las rutas absolutas basadas en root_directory"""
        env = self._config.get('environment', {})
        root_dir = env.get('root_directory', '')
        base_dir = env.get('base_directory', '')
        
        # Si root_directory está vacío, usar el directorio del archivo config.json
        if not root_dir:
            root_dir = str(self.config_path.parent)
        
        # Si base_directory está vacío, usar root_directory
        if not base_dir:
            base_dir = root_dir
        
        self._root_directory = Path(root_dir)
        self._base_directory = Path(base_dir)
    
    # ========================================================================
    # Propiedades de entorno y rutas
    # ========================================================================
    
    @property
    def root_directory(self) -> Path:
        """Directorio raíz del proyecto"""
        return self._root_directory
    
    @property
    def base_directory(self) -> Path:
        """Directorio base del proyecto"""
        return self._base_directory
    
    @property
    def models_directory(self) -> Path:
        """Directorio de modelos"""
        path = self._config.get('paths', {}).get('models', 'models')
        return self._root_directory / path
    
    @property
    def temp_directory(self) -> Path:
        """Directorio temporal"""
        path = self._config.get('paths', {}).get('temp', 'temp')
        return self._root_directory / path
    
    @property
    def data_directory(self) -> Path:
        """Directorio de datos"""
        path = self._config.get('paths', {}).get('data', 'data')
        return self._root_directory / path
    
    @property
    def uploaded_recordings_directory(self) -> Path:
        """Directorio de grabaciones subidas"""
        path = self._config.get('paths', {}).get('uploaded_recordings', 'data/uploaded_recordings')
        return self._root_directory / path
    
    @property
    def converted_recordings_directory(self) -> Path:
        """Directorio de grabaciones convertidas"""
        path = self._config.get('paths', {}).get('converted_recordings', 'data/converted_audio_recordings')
        return self._root_directory / path
    
    @property
    def database_directory(self) -> Path:
        """Directorio de base de datos"""
        path = self._config.get('paths', {}).get('database', 'db')
        return self._root_directory / path
    
    @property
    def mock_data_directory(self) -> Path:
        """Directorio de datos mock"""
        path = self._config.get('paths', {}).get('mock_data', 'mock_data')
        return self._base_directory / path
    
    @property
    def audios_directory(self) -> Path:
        """Directorio de archivos de audio"""
        path = self._config.get('paths', {}).get('audios', 'mock_data/audios')
        return self._base_directory / path
    
    @property
    def results_directory(self) -> Path:
        """Directorio para guardar resultados de procesamiento"""
        path = self._config.get('paths', {}).get('results', 'data/results')
        return self._root_directory / path
    
    # ========================================================================
    # Propiedades de modelos
    # ========================================================================
    
    @property
    def speech_models(self) -> List[str]:
        """Lista de modelos de speech disponibles"""
        return self._config.get('models', {}).get('speech', {}).get('available', [])
    
    @property
    def default_speech_model(self) -> str:
        """Modelo de speech por defecto"""
        return self._config.get('models', {}).get('speech', {}).get('default', 'openai/whisper-large-v3')
    
    @property
    def speech_model_path(self) -> Path:
        """Ruta del modelo de speech por defecto"""
        return self.models_directory / self.default_speech_model
    
    @property
    def summary_models(self) -> List[List[str]]:
        """Lista de modelos de resumen disponibles"""
        return self._config.get('models', {}).get('summary', {}).get('available', [])
    
    @property
    def default_summary_model(self) -> List[str]:
        """Modelo de resumen por defecto"""
        return self._config.get('models', {}).get('summary', {}).get('default', ['QuantFactory/phi-3-mini-4k-instruct-gguf', 'Phi-3-mini-4k-instruct.Q5_0.gguf'])
    
    @property
    def summary_model_path(self) -> Path:
        """Ruta del modelo de resumen por defecto"""
        return self.models_directory / self.default_summary_model[0]
    
    @property
    def classification_model_path(self) -> Path:
        """Ruta del modelo de clasificación zero-shot"""
        path_str = self._config.get('models', {}).get('classification', {}).get('model_path', '/data/scr/transcriptions/models/bart-large-mnli')
        # Si es una ruta absoluta, usarla directamente
        if Path(path_str).is_absolute():
            return Path(path_str)
        # Si es relativa, construirla desde root_directory
        return self._root_directory / path_str
    
    @property
    def classification_labels(self) -> list:
        """Lista de etiquetas para clasificación bancaria"""
        default_labels = [
            "account inquiry and balance check",
            "transaction dispute and investigation",
            "fraud alert and security incident",
            "wire transfer and payment processing",
            "new account opening and KYC documentation",
            "loan application and credit services",
            "investment advisory and portfolio management",
            "card services and ATM issues",
            "regulatory compliance and documentation",
            "private personal conversation"
        ]
        user_labels = self._config.get('models', {}).get('classification', {}).get('labels', [])
        return user_labels if user_labels else default_labels
    
    @property
    def classification_label_descriptions(self) -> dict:
        """Descripciones de las etiquetas de clasificación bancaria"""
        default_descriptions = {
            "account inquiry and balance check": "Customer asking about account balance, transaction history, account statements, recent deposits or withdrawals, account activity review, or account status verification",
            "transaction dispute and investigation": "Customer reporting missing transactions, unauthorized charges, transaction errors, payment not received, incorrect amounts, or requesting investigation of account activity",
            "fraud alert and security incident": "Suspicious account activity, fraud detection, security breach, identity theft, account compromise, blocked transactions due to security, or fraud prevention measures",
            "wire transfer and payment processing": "International wire transfers, domestic transfers, bill payments, payment processing, payment instructions, SWIFT transfers, or payment authorization",
            "new account opening and KYC documentation": "Opening new bank account, savings account, checking account, investment account, completing KYC forms, providing identification documents, account registration, or initial account setup procedures",
            "loan application and credit services": "Loan application process, mortgage application, credit line request, loan approval, interest rates discussion, loan terms negotiation, or credit assessment",
            "investment advisory and portfolio management": "Investment advice, portfolio review, investment options, mutual funds, stocks, bonds, retirement planning, wealth management, or financial planning consultation",
            "card services and ATM issues": "Debit card problems, credit card issues, ATM card replacement, card activation, PIN reset, card declined, card limits, or card-related services",
            "regulatory compliance and documentation": "KYC documentation updates, regulatory requirements, compliance forms, annual documentation review, tax documentation, regulatory reporting, or compliance procedures",
            "private personal conversation": "Personal matters unrelated to banking, casual conversation, social discussion, non-business topics, or private personal issues not related to financial services"
        }
        user_descriptions = self._config.get('models', {}).get('classification', {}).get('label_descriptions', {})
        # Combinar descripciones por defecto con las del usuario (las del usuario tienen prioridad)
        default_descriptions.update(user_descriptions)
        return default_descriptions
    
    @property
    def classification_confidence_thresholds(self) -> dict:
        """Umbrales de confianza para clasificación"""
        return self._config.get('models', {}).get('classification', {}).get('confidence_thresholds', {
            "high": 0.65,
            "medium": 0.45
        })
    
    @property
    def classification_method(self) -> str:
        """Método de clasificación a usar: 'zero-shot' o 'finbert'"""
        return self._config.get('models', {}).get('classification', {}).get('method', 'zero-shot')
    
    @property
    def finbert_base_model(self) -> str:
        """Modelo base de FinBERT desde HuggingFace"""
        return self._config.get('models', {}).get('classification', {}).get('finbert', {}).get('base_model', 'ProsusAI/finbert')
    
    @property
    def finbert_model_path(self) -> Path:
        """Ruta del modelo FinBERT fine-tuneado (opcional)"""
        finbert_config = self._config.get('models', {}).get('classification', {}).get('finbert', {})
        path_str = finbert_config.get('model_path', None)
        
        if path_str is None:
            return None
        
        # Si es una ruta absoluta, usarla directamente
        if Path(path_str).is_absolute():
            return Path(path_str)
        # Si es relativa, construirla desde root_directory
        return self._root_directory / path_str
    
    @property
    def finbert_use_finetuned(self) -> bool:
        """Si usar modelo fine-tuneado de FinBERT (si existe)"""
        return self._config.get('models', {}).get('classification', {}).get('finbert', {}).get('use_finetuned', True)
    
    # ========================================================================
    # Propiedades de ConnectAPI
    # ========================================================================
    
    @property
    def connectapi_base_url(self) -> str:
        """URL base del servidor ConnectAPI"""
        return self._config.get('connectapi', {}).get('base_url', '').rstrip('/')
    
    @property
    def connectapi_client_id(self) -> str:
        """Client ID para autenticación OAuth2"""
        return self._config.get('connectapi', {}).get('client_id', '')
    
    @property
    def connectapi_client_secret(self) -> str:
        """Client Secret para autenticación OAuth2"""
        return self._config.get('connectapi', {}).get('client_secret', '')
    
    @property
    def connectapi_token_url(self) -> str:
        """URL para obtener el token de acceso"""
        token_path = self._config.get('connectapi', {}).get('token_url', '/oauth/token')
        if token_path.startswith('/'):
            return f"{self.connectapi_base_url}{token_path}"
        return token_path
    
    @property
    def connectapi_api_version(self) -> str:
        """Versión de la API"""
        return self._config.get('connectapi', {}).get('api_version', 'v1')
    
    @property
    def connectapi_timeout(self) -> int:
        """Timeout para las peticiones HTTP en segundos"""
        return self._config.get('connectapi', {}).get('timeout', 30)
    
    @property
    def connectapi_verify_ssl(self) -> bool:
        """Si se debe verificar el certificado SSL"""
        return self._config.get('connectapi', {}).get('verify_ssl', True)
    
    # ========================================================================
    # Propiedades de SingleStore
    # ========================================================================
    
    @property
    def singlestore_host(self) -> str:
        """Host de SingleStore"""
        return self._config.get('singlestore', {}).get('host', 'localhost')
    
    @property
    def singlestore_port(self) -> int:
        """Puerto de SingleStore"""
        return self._config.get('singlestore', {}).get('port', 3306)
    
    @property
    def singlestore_user(self) -> str:
        """Usuario de SingleStore"""
        return self._config.get('singlestore', {}).get('user', 'root')
    
    @property
    def singlestore_password(self) -> str:
        """Contraseña de SingleStore"""
        return self._config.get('singlestore', {}).get('password', '')
    
    @property
    def singlestore_database(self) -> str:
        """Base de datos de SingleStore"""
        return self._config.get('singlestore', {}).get('database', 'connectapi')
    
    # ========================================================================
    # Propiedades del Mock Server
    # ========================================================================
    
    @property
    def mock_server_host(self) -> str:
        """Host del servidor mock"""
        return self._config.get('mock_server', {}).get('host', '0.0.0.0')
    
    @property
    def mock_server_port(self) -> int:
        """Puerto del servidor mock"""
        return self._config.get('mock_server', {}).get('port', 5000)
    
    @property
    def mock_server_credentials(self) -> Dict[str, str]:
        """
        Credenciales del servidor mock
        Los valores ya están desencriptados automáticamente en _load_config
        """
        return self._config.get('mock_server', {}).get('credentials', {})
    
    @property
    def mock_server_client_url(self) -> str:
        """URL para que los clientes se conecten al servidor mock (siempre localhost)"""
        host = self.mock_server_host
        # Si el host es 0.0.0.0, usar localhost para conexiones del cliente
        if host == '0.0.0.0':
            host = 'localhost'
        return f"http://{host}:{self.mock_server_port}"
    
    # ========================================================================
    # Propiedades de RabbitMQ
    # ========================================================================
    
    @property
    def rabbitmq_host(self) -> str:
        """Host de RabbitMQ"""
        return self._config.get('rabbitmq', {}).get('host', 'localhost')
    
    @property
    def rabbitmq_port(self) -> int:
        """Puerto de RabbitMQ"""
        return self._config.get('rabbitmq', {}).get('port', 5672)
    
    @property
    def rabbitmq_username(self) -> str:
        """Usuario de RabbitMQ"""
        return self._config.get('rabbitmq', {}).get('username', 'guest')
    
    @property
    def rabbitmq_password(self) -> str:
        """Contraseña de RabbitMQ (ya desencriptada)"""
        return self._config.get('rabbitmq', {}).get('password', 'guest')
    
    @property
    def rabbitmq_vhost(self) -> str:
        """Virtual host de RabbitMQ"""
        return self._config.get('rabbitmq', {}).get('vhost', '/')
    
    @property
    def rabbitmq_broker_url(self) -> str:
        """URL completa del broker RabbitMQ para Celery"""
        from urllib.parse import quote_plus
        
        username = self.rabbitmq_username
        password = self.rabbitmq_password
        host = self.rabbitmq_host
        port = self.rabbitmq_port
        vhost = self.rabbitmq_vhost
        
        # Normalizar vhost: si es "/" o vacío, usar "/" sin escapar
        # Si tiene otro valor, quitar / inicial y escapar
        if vhost == '/' or vhost == '':
            vhost_escaped = ''
        else:
            vhost_clean = vhost.lstrip('/')
            vhost_escaped = quote_plus(vhost_clean)
        
        # Escapar caracteres especiales en username y password para la URL
        username_escaped = quote_plus(username)
        password_escaped = quote_plus(password)
        
        # Construir URL: si vhost es "/", no agregar nada después de la barra
        if vhost_escaped:
            return f"amqp://{username_escaped}:{password_escaped}@{host}:{port}/{vhost_escaped}"
        else:
            # Para vhost "/", usar formato amqp://user:pass@host:port/
            return f"amqp://{username_escaped}:{password_escaped}@{host}:{port}/"
    
    # ========================================================================
    # Propiedades de Redis
    # ========================================================================
    
    @property
    def redis_host(self) -> str:
        """Host de Redis"""
        return self._config.get('redis', {}).get('host', '127.0.0.1')
    
    @property
    def redis_port(self) -> int:
        """Puerto de Redis"""
        return self._config.get('redis', {}).get('port', 6379)
    
    @property
    def redis_db(self) -> int:
        """Base de datos de Redis"""
        return self._config.get('redis', {}).get('db', 0)
    
    @property
    def redis_backend_url(self) -> str:
        """URL completa del backend Redis para Celery"""
        host = self.redis_host
        port = self.redis_port
        db = self.redis_db
        return f"redis://{host}:{port}/{db}"
    
    # ========================================================================
    # Propiedades de Flask
    # ========================================================================
    
    @property
    def flask_host(self) -> str:
        """Host del servidor Flask"""
        return self._config.get('flask', {}).get('host', '0.0.0.0')
    
    @property
    def flask_port(self) -> int:
        """Puerto del servidor Flask"""
        return self._config.get('flask', {}).get('port', 5000)
    
    @property
    def flask_debug(self) -> bool:
        """Modo debug de Flask"""
        return self._config.get('flask', {}).get('debug', False)
    
    # ========================================================================
    # Propiedades de Ollama
    # ========================================================================
    
    @property
    def ollama_url(self) -> str:
        """URL del endpoint de Ollama"""
        return self._config.get('ollama', {}).get('url', 'http://localhost:11434/api/generate')
    
    @property
    def ollama_model(self) -> str:
        """Modelo de Ollama a usar"""
        return self._config.get('ollama', {}).get('model', 'llama3.3')
    
    @property
    def ollama_timeout(self) -> int:
        """Timeout para las peticiones a Ollama en segundos"""
        return self._config.get('ollama', {}).get('timeout', 120)
    
    @property
    def ollama_options(self) -> Dict[str, Any]:
        """
        Opciones adicionales para las peticiones a Ollama
        
        Nota sobre GPU: Para que Ollama use GPU, el servidor Ollama debe estar configurado
        con CUDA_VISIBLE_DEVICES o iniciado con soporte GPU. Las opciones aquí solo afectan
        el comportamiento de generación, no la selección de dispositivo.
        Para usar GPU, asegúrate de que el servidor Ollama esté corriendo con soporte GPU.
        """
        default_options = {
            'num_predict': 4096,
            'stop': ['<|end|>']
        }
        # Si hay opciones personalizadas en config.json, combinarlas con las por defecto
        user_options = self._config.get('ollama', {}).get('options', {})
        default_options.update(user_options)
        return default_options
    
    # Propiedades de vLLM
    @property
    def vllm_url(self) -> str:
        """URL del endpoint de vLLM (OpenAI-compatible)"""
        return self._config.get('vllm', {}).get('url', os.getenv('VLLM_API_URL', 'http://localhost:8000/v1/chat/completions'))
    
    @property
    def vllm_model(self) -> str:
        """Modelo de vLLM a usar"""
        return self._config.get('vllm', {}).get('model', os.getenv('VLLM_MODEL', 'Llama-3.3-70B-Instruct-FP8'))
    
    @property
    def vllm_timeout(self) -> int:
        """Timeout para las peticiones a vLLM en segundos"""
        return self._config.get('vllm', {}).get('timeout', int(os.getenv('VLLM_TIMEOUT', '300')))
    
    @property
    def use_vllm(self) -> bool:
        """Si True, usar vLLM en lugar de Ollama"""
        print(f"[CONFIG] ===== use_vllm property called =====")
        
        # PRIORIDAD 1: Verificar variable de entorno primero (tiene mayor prioridad)
        use_vllm_env_raw = os.getenv('USE_VLLM', None)
        print(f"[CONFIG] USE_VLLM environment variable: {use_vllm_env_raw} (type: {type(use_vllm_env_raw)})")
        
        if use_vllm_env_raw is not None:
            use_vllm_env = str(use_vllm_env_raw).lower().strip()
            result = use_vllm_env in ('true', '1', 'yes', 'on')
            print(f"[CONFIG] use_vllm from environment variable (PRIORITY): {result} (USE_VLLM={use_vllm_env_raw} -> {use_vllm_env})")
            print(f"[CONFIG] ==========================================")
            return result
        
        # PRIORIDAD 2: Si no hay variable de entorno, verificar config.json
        print(f"[CONFIG] USE_VLLM not set in environment, checking config.json...")
        vllm_config = self._config.get('vllm', {})
        print(f"[CONFIG] vllm_config from _config: {vllm_config}")
        print(f"[CONFIG] vllm_config type: {type(vllm_config)}")
        print(f"[CONFIG] vllm_config is empty: {not bool(vllm_config)}")
        print(f"[CONFIG] Full _config keys: {list(self._config.keys())}")
        
        # Debug: mostrar qué hay en la configuración
        if vllm_config:
            print(f"[CONFIG] vllm config found: {vllm_config}")
            print(f"[CONFIG] vllm.enabled value: {vllm_config.get('enabled')} (type: {type(vllm_config.get('enabled'))})")
            print(f"[CONFIG] 'enabled' in vllm_config: {'enabled' in vllm_config}")
        else:
            print(f"[CONFIG] WARNING: vllm_config is empty or None!")
            # Intentar leer directamente del archivo para debug
            try:
                import json
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    direct_config = json.load(f)
                    print(f"[CONFIG] Direct file read - all keys: {list(direct_config.keys())}")
                    if 'vllm' in direct_config:
                        print(f"[CONFIG] vllm found in direct file read: {direct_config.get('vllm')}")
                    else:
                        print(f"[CONFIG] vllm NOT found in direct file read!")
            except Exception as e:
                print(f"[CONFIG] Error reading config file directly: {e}")
        
        if 'enabled' in vllm_config:
            enabled = vllm_config.get('enabled', False)
            print(f"[CONFIG] Processing enabled from config.json: {enabled} (type: {type(enabled)})")
            # Manejar tanto boolean como string, int (1/0), etc.
            if isinstance(enabled, bool):
                result = enabled
            elif isinstance(enabled, str):
                result = enabled.lower().strip() in ('true', '1', 'yes', 'on')
            elif isinstance(enabled, (int, float)):
                result = bool(enabled)
            else:
                result = False
            
            print(f"[CONFIG] use_vllm computed from config.json: {result}")
            print(f"[CONFIG] ==========================================")
            return result
        
        # Si no está en ningún lado, por defecto False
        print(f"[CONFIG] vllm.enabled not found in config.json either, defaulting to False")
        print(f"[CONFIG] ==========================================")
        return False
    
    # ========================================================================
    # Propiedades de Diarización (resemblyzer - completamente offline)
    # ========================================================================
    
    @property
    def diarization_method(self) -> str:
        """Método de diarización a usar (solo resemblyzer está soportado)"""
        return self._config.get('diarization', {}).get('method', 'resemblyzer')
    
    @property
    def use_diarization(self) -> bool:
        """Si usar diarización de hablantes"""
        # Verificar primero en workflow.steps.diarization, luego en diarization.enabled (backward compatibility)
        workflow_enabled = self._config.get('workflow', {}).get('steps', {}).get('diarization', {}).get('enabled', None)
        if workflow_enabled is not None:
            return workflow_enabled
        return self._config.get('diarization', {}).get('enabled', True)
    
    # ========================================================================
    # Propiedades de Extracción de Entidades
    # ========================================================================
    
    @property
    def entity_extraction_model(self) -> str:
        """Modelo de SpaCy a usar para extracción de entidades"""
        return self._config.get('entity_extraction', {}).get('model', 'es_core_news_lg')
    
    @property
    def entity_extraction_include_custom(self) -> bool:
        """Si incluir extracción personalizada de montos, cuentas y productos financieros"""
        return self._config.get('entity_extraction', {}).get('include_custom_extraction', True)
    
    # ========================================================================
    # Propiedades del Workflow
    # ========================================================================
    
    @property
    def workflow_step_enabled(self) -> Dict[str, bool]:
        """
        Retorna un diccionario con el estado de cada paso del workflow.
        
        Returns:
            Dict con claves: diarization, sentiment_analysis, summary, 
            category_classification, recommendations, priority_items, entity_extraction
        """
        steps = self._config.get('workflow', {}).get('steps', {})
        return {
            'diarization': steps.get('diarization', {}).get('enabled', True),
            'sentiment_analysis': steps.get('sentiment_analysis', {}).get('enabled', True),
            'summary': steps.get('summary', {}).get('enabled', True),
            'category_classification': steps.get('category_classification', {}).get('enabled', True),
            'recommendations': steps.get('recommendations', {}).get('enabled', True),
            'priority_items': steps.get('priority_items', {}).get('enabled', True),
            'entity_extraction': steps.get('entity_extraction', {}).get('enabled', True)
        }
    
    def is_workflow_step_enabled(self, step_name: str) -> bool:
        """
        Verifica si un paso específico del workflow está habilitado.
        
        Args:
            step_name: Nombre del paso ('diarization', 'sentiment_analysis', 
                      'summary', 'category_classification', 'recommendations', 
                      'priority_items', 'entity_extraction')
        
        Returns:
            True si el paso está habilitado, False en caso contrario
        """
        steps = self._config.get('workflow', {}).get('steps', {})
        return steps.get(step_name, {}).get('enabled', True)
    
    # Propiedades legacy de Pyannote (mantenidas para compatibilidad)
    # ========================================================================
    
    @property
    def pyannote_model_name(self) -> str:
        """Nombre del modelo de pyannote para diarización (legacy, no usado)"""
        return self._config.get('pyannote', {}).get('model_name', 'pyannote/speaker-diarization-community-1')
    
    @property
    def pyannote_huggingface_token(self) -> str:
        """Token de HuggingFace para acceder a modelos de pyannote (legacy, no usado)"""
        return self._config.get('pyannote', {}).get('huggingface_token', '')
    
    @property
    def pyannote_model_path(self) -> str:
        """Ruta local al modelo de pyannote (legacy, no usado)"""
        return self._config.get('pyannote', {}).get('model_path', '')
    
    # ========================================================================
    # Métodos helper para compatibilidad con código existente
    # ========================================================================
    
    def get_connectapi_config_dict(self, use_mock: bool = False) -> Dict:
        """
        Retorna un diccionario compatible con ConnectAPIConfig
        
        Args:
            use_mock: Si es True, usa la URL del mock server en lugar de la URL de producción
        """
        base_url = self.mock_server_client_url if use_mock else self.connectapi_base_url
        # Si usamos mock, también usar las credenciales del mock server
        if use_mock:
            # Obtener las primeras credenciales del mock server
            mock_creds = list(self.mock_server_credentials.items())
            client_id = mock_creds[0][0] if mock_creds else "test_client"
            client_secret = mock_creds[0][1] if mock_creds else "test_secret"
            verify_ssl = False  # Mock server no usa SSL
        else:
            client_id = self.connectapi_client_id
            client_secret = self.connectapi_client_secret
            verify_ssl = self.connectapi_verify_ssl
        
        return {
            'base_url': base_url,
            'client_id': client_id,
            'client_secret': client_secret,
            'token_url': self._config.get('connectapi', {}).get('token_url', '/oauth/token'),
            'api_version': self.connectapi_api_version,
            'timeout': self.connectapi_timeout,
            'verify_ssl': verify_ssl,
            'singlestore': {
                'host': self.singlestore_host,
                'port': self.singlestore_port,
                'user': self.singlestore_user,
                'password': self.singlestore_password,
                'database': self.singlestore_database
            }
        }


# Instancia global de configuración
_config_instance: Optional[Config] = None


def get_config(config_path: Optional[str] = None, force_reload: bool = False) -> Config:
    """
    Obtiene la instancia singleton de configuración
    
    Args:
        config_path: Ruta al archivo de configuración (opcional)
        force_reload: Si True, fuerza la recarga del config incluso si ya existe una instancia
        
    Returns:
        Config: Instancia de configuración
    """
    global _config_instance
    if force_reload:
        print(f"[CONFIG] Force reload requested, resetting singleton")
        # Resetear tanto la instancia global como la de la clase
        _config_instance = None
        Config._instance = None
        Config._config = None
    
    if _config_instance is None:
        _config_instance = Config(config_path, force_reload=force_reload)
    return _config_instance

