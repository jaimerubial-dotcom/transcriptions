"""
Utilidades de encriptación para passwords y secrets en la configuración
Usa Fernet (symmetric encryption) de la librería cryptography
"""

import os
import base64
import re
from pathlib import Path
from typing import Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


class CryptoManager:
    """Gestor de encriptación/desencriptación para valores sensibles"""
    
    _fernet_instance: Optional[Fernet] = None
    
    @classmethod
    def _get_encryption_key(cls) -> bytes:
        """
        Obtiene la clave de encriptación desde variable de entorno o archivo
        
        Prioridad:
        1. Variable de entorno ENCRYPTION_KEY (clave en base64)
        2. Archivo .encryption_key en el directorio raíz (clave en base64)
        3. Genera una nueva clave si no existe (solo para desarrollo)
        
        Returns:
            bytes: Clave de encriptación Fernet
        """
        # Intentar desde variable de entorno
        env_key = os.getenv('ENCRYPTION_KEY')
        if env_key:
            try:
                # Limpiar espacios en blanco al inicio y final
                env_key = env_key.strip()
                
                # Eliminar comillas si están presentes (pueden venir de export)
                env_key = env_key.strip('"').strip("'")
                
                # Limpiar caracteres no válidos para base64url (solo mantener caracteres válidos)
                # Base64url usa: A-Z, a-z, 0-9, -, _ (y = para padding)
                # IMPORTANTE: No eliminar = ya que puede ser parte del padding válido
                env_key_clean = re.sub(r'[^A-Za-z0-9\-_=]', '', env_key)
                
                # Una clave Fernet en base64 tiene exactamente 44 caracteres (sin padding adicional)
                # Verificar longitud
                if len(env_key_clean) == 44:
                    # Tiene el tamaño correcto, usar tal cual
                    key_to_decode = env_key_clean
                elif len(env_key_clean) < 44:
                    # Muy corta, probablemente falta algo o se eliminaron caracteres válidos
                    raise ValueError(
                        f"ENCRYPTION_KEY parece estar incompleta o tiene caracteres inválidos. "
                        f"Longitud después de limpiar: {len(env_key_clean)} caracteres (esperado: 44). "
                        f"Longitud original: {len(env_key)} caracteres. "
                        f"Verifica que la clave sea exactamente 44 caracteres en base64url."
                    )
                else:
                    # Más larga de lo esperado
                    # Podría tener padding extra o caracteres al final
                    # Intentar con los primeros 44 caracteres (sin padding)
                    if env_key_clean[:44].endswith('='):
                        # Si los primeros 44 terminan con =, podría ser padding válido
                        # Pero una clave Fernet de 32 bytes en base64url tiene exactamente 44 caracteres sin padding
                        raise ValueError(
                            f"ENCRYPTION_KEY tiene longitud incorrecta: {len(env_key_clean)} caracteres "
                            f"(esperado: 44). Los primeros 44 caracteres: {env_key_clean[:44]}"
                        )
                    key_to_decode = env_key_clean[:44]
                
                # Verificar que la longitud es múltiplo de 4 (requisito de base64)
                # 44 es múltiplo de 4, así que no debería necesitar padding adicional
                if len(key_to_decode) % 4 != 0:
                    # Esto no debería pasar con 44 caracteres, pero por si acaso
                    missing_padding = 4 - (len(key_to_decode) % 4)
                    key_to_decode += '=' * missing_padding
                
                # Decodificar base64
                # Una clave Fernet válida en base64 (44 caracteres) debe decodificarse a exactamente 32 bytes
                decoded_key = base64.urlsafe_b64decode(key_to_decode.encode())
                
                # Verificar que tenemos exactamente 32 bytes (no más, no menos)
                if len(decoded_key) != 32:
                    raise ValueError(
                        f"ENCRYPTION_KEY decodificada tiene tamaño incorrecto: {len(decoded_key)} bytes "
                        f"(esperado: exactamente 32 bytes). Esto indica que la clave base64 no es válida. "
                        f"Longitud original: {len(env_key)} caracteres, "
                        f"después de limpiar: {len(env_key_clean)} caracteres, "
                        f"cadena a decodificar: {len(key_to_decode)} caracteres"
                    )
                
                # Verificar que la clave es válida creando un objeto Fernet
                # Esto valida que los 32 bytes forman una clave Fernet válida
                try:
                    Fernet(decoded_key)
                except Exception as fernet_error:
                    raise ValueError(
                        f"ENCRYPTION_KEY no es una clave Fernet válida: {fernet_error}. "
                        f"La clave debe ser exactamente 32 bytes cuando se decodifica desde base64."
                    )
                
                return decoded_key
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(f"ENCRYPTION_KEY inválida: {e}. Debe ser una clave Fernet en base64 (44 caracteres).")
        
        # Intentar desde archivo
        root_dir = Path(__file__).parent
        key_file = root_dir / '.encryption_key'
        if key_file.exists():
            try:
                with open(key_file, 'rb') as f:
                    key_data = f.read()
                    # Eliminar espacios en blanco y saltos de línea (CRLF, LF, CR, espacios, tabs)
                    key_data = key_data.strip()
                    
                    # Decodificar a string y limpiar
                    try:
                        key_str = key_data.decode('utf-8').strip()
                    except UnicodeDecodeError:
                        # Si no se puede decodificar como UTF-8, tratar como bytes directamente
                        key_str = key_data.decode('latin-1').strip()
                    
                    # Limpiar caracteres no válidos para base64url
                    # Base64url usa: A-Z, a-z, 0-9, -, _ (y = para padding)
                    key_str_clean = re.sub(r'[^A-Za-z0-9\-_=]', '', key_str)
                    
                    # Una clave Fernet en base64 tiene exactamente 44 caracteres
                    # Verificar longitud antes de agregar padding
                    if len(key_str_clean) == 44:
                        # Tiene el tamaño correcto, no agregar padding
                        key_to_decode = key_str_clean
                    elif len(key_str_clean) < 44:
                        # Muy corta, probablemente falta algo
                        raise ValueError(f"Clave en archivo parece estar incompleta. Longitud: {len(key_str_clean)} caracteres (esperado: 44)")
                    else:
                        # Más larga de lo esperado, usar solo los primeros 44 caracteres
                        key_to_decode = key_str_clean[:44]
                    
                    # Agregar padding solo si es necesario y la longitud no es múltiplo de 4
                    # Pero 44 ya es múltiplo de 4, así que no debería ser necesario
                    missing_padding = len(key_to_decode) % 4
                    if missing_padding:
                        key_to_decode += '=' * (4 - missing_padding)
                    
                    # Decodificar base64
                    try:
                        # Una clave Fernet válida en base64 (44 caracteres) debe decodificarse a exactamente 32 bytes
                        decoded_key = base64.urlsafe_b64decode(key_to_decode.encode())
                        
                        # Verificar que tenemos exactamente 32 bytes (no más, no menos)
                        if len(decoded_key) != 32:
                            raise ValueError(
                                f"Clave decodificada tiene tamaño incorrecto: {len(decoded_key)} bytes "
                                f"(esperado: exactamente 32 bytes). Esto indica que la clave base64 no es válida. "
                                f"Longitud original: {len(key_str)} caracteres, "
                                f"después de limpiar: {len(key_str_clean)} caracteres, "
                                f"cadena a decodificar: {len(key_to_decode)} caracteres"
                            )
                        
                        # Verificar que la clave es válida creando un objeto Fernet
                        # Esto valida que los 32 bytes forman una clave Fernet válida
                        try:
                            Fernet(decoded_key)
                        except Exception as fernet_error:
                            raise ValueError(
                                f"Clave en archivo no es una clave Fernet válida: {fernet_error}. "
                                f"La clave debe ser exactamente 32 bytes cuando se decodifica desde base64."
                            )
                        
                        return decoded_key
                    except ValueError:
                        raise
                    except Exception as decode_error:
                        raise ValueError(f"Error decodificando clave base64: {decode_error}. Longitud de la cadena: {len(key_to_decode)}")
            except ValueError:
                raise
            except Exception as e:
                raise ValueError(f"Error leyendo archivo de clave: {e}")
        
        # Si no hay clave, generar una nueva (solo para desarrollo)
        # En producción, esto NO debe suceder
        if os.getenv('ENVIRONMENT', '').lower() != 'production':
            print("[WARNING] No se encontró clave de encriptación. Generando una nueva para desarrollo.")
            print("[WARNING] Esta clave debe guardarse de forma segura para poder desencriptar los valores.")
            new_key = Fernet.generate_key()
            # Guardar en archivo para referencia (NO hacer commit de este archivo)
            with open(key_file, 'wb') as f:
                # Escribir sin salto de línea para evitar problemas entre Windows y Linux
                f.write(base64.urlsafe_b64encode(new_key))
            print(f"[INFO] Clave generada y guardada en: {key_file}")
            print(f"[INFO] Para usar esta clave, establece la variable de entorno:")
            print(f"[INFO]   ENCRYPTION_KEY={base64.urlsafe_b64encode(new_key).decode()}")
            return new_key
        
        raise ValueError(
            "No se encontró clave de encriptación. "
            "Establece la variable de entorno ENCRYPTION_KEY o crea el archivo .encryption_key"
        )
    
    @classmethod
    def _get_fernet(cls) -> Fernet:
        """Obtiene la instancia Fernet (singleton)"""
        if cls._fernet_instance is None:
            key = cls._get_encryption_key()
            cls._fernet_instance = Fernet(key)
        return cls._fernet_instance
    
    @classmethod
    def encrypt(cls, value: str) -> str:
        """
        Encripta un valor string
        
        Args:
            value: Valor a encriptar
            
        Returns:
            str: Valor encriptado en base64 (prefijo: ENCRYPTED:)
        """
        if not value:
            return value
        
        # Si ya está encriptado, retornar tal cual
        if value.startswith('ENCRYPTED:'):
            return value
        
        fernet = cls._get_fernet()
        encrypted = fernet.encrypt(value.encode())
        return f"ENCRYPTED:{base64.urlsafe_b64encode(encrypted).decode()}"
    
    @classmethod
    def decrypt(cls, value: str) -> str:
        """
        Desencripta un valor string
        
        Args:
            value: Valor encriptado (con prefijo ENCRYPTED:)
            
        Returns:
            str: Valor desencriptado
            
        Raises:
            ValueError: Si el valor no está encriptado o la clave es incorrecta
        """
        if not value:
            return value
        
        # Si no está encriptado, retornar tal cual
        if not value.startswith('ENCRYPTED:'):
            return value
        
        try:
            encrypted_data = value.replace('ENCRYPTED:', '')
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_data.encode())
            fernet = cls._get_fernet()
            decrypted = fernet.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception as e:
            raise ValueError(f"Error desencriptando valor: {e}. Verifica que la clave de encriptación sea correcta.")
    
    @classmethod
    def generate_key(cls) -> str:
        """
        Genera una nueva clave de encriptación Fernet
        
        Returns:
            str: Clave en base64 para usar en ENCRYPTION_KEY (exactamente 44 caracteres)
        """
        # Fernet.generate_key() devuelve bytes raw de 32 bytes
        key_bytes = Fernet.generate_key()
        
        # Verificar que son exactamente 32 bytes
        if len(key_bytes) != 32:
            raise ValueError(f"Fernet.generate_key() devolvió {len(key_bytes)} bytes, esperado 32")
        
        # Codificar en base64url
        encoded_bytes = base64.urlsafe_b64encode(key_bytes)
        encoded = encoded_bytes.decode('utf-8')
        
        # Verificar que tiene exactamente 44 caracteres
        if len(encoded) != 44:
            # Si no tiene 44 caracteres, algo está mal
            # Intentar decodificar para verificar que es válida
            try:
                decoded = base64.urlsafe_b64decode(encoded.encode())
                if len(decoded) == 32:
                    # Es válida pero tiene longitud incorrecta, usar solo los primeros 44
                    if len(encoded) > 44:
                        encoded = encoded[:44]
                    else:
                        raise ValueError(
                            f"La clave codificada tiene {len(encoded)} caracteres, esperado 44. "
                            f"Clave: {encoded}"
                        )
                else:
                    raise ValueError(
                        f"La clave decodificada tiene {len(decoded)} bytes, esperado 32. "
                        f"Clave codificada: {encoded}"
                    )
            except Exception as e:
                raise ValueError(
                    f"Error procesando clave generada: {e}. "
                    f"Longitud: {len(encoded)} caracteres. Clave: {encoded}"
                )
        
        # Verificar que la clave decodificada es válida
        try:
            decoded_key = base64.urlsafe_b64decode(encoded.encode())
            if len(decoded_key) != 32:
                raise ValueError(f"Clave decodificada tiene {len(decoded_key)} bytes, esperado 32")
            Fernet(decoded_key)  # Validar que es una clave Fernet válida
        except Exception as e:
            raise ValueError(f"La clave generada no es válida: {e}")
        
        return encoded


def encrypt_value(value: str) -> str:
    """Función helper para encriptar un valor"""
    return CryptoManager.encrypt(value)


def decrypt_value(value: str) -> str:
    """Función helper para desencriptar un valor"""
    return CryptoManager.decrypt(value)


def generate_encryption_key() -> str:
    """Función helper para generar una nueva clave"""
    return CryptoManager.generate_key()

