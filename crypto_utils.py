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
                env_key_clean = re.sub(r'[^A-Za-z0-9\-_=]', '', env_key)
                
                # Una clave Fernet en base64 tiene exactamente 44 caracteres
                # Verificar longitud antes de agregar padding
                if len(env_key_clean) == 44:
                    # Tiene el tamaño correcto, no agregar padding
                    key_to_decode = env_key_clean
                elif len(env_key_clean) < 44:
                    # Muy corta, probablemente falta algo
                    raise ValueError(f"ENCRYPTION_KEY parece estar incompleta. Longitud: {len(env_key_clean)} caracteres (esperado: 44)")
                else:
                    # Más larga de lo esperado, usar solo los primeros 44 caracteres
                    key_to_decode = env_key_clean[:44]
                
                # Agregar padding solo si es necesario y la longitud no es múltiplo de 4
                # Pero 44 ya es múltiplo de 4, así que no debería ser necesario
                missing_padding = len(key_to_decode) % 4
                if missing_padding:
                    key_to_decode += '=' * (4 - missing_padding)
                
                # Decodificar base64
                decoded_key = base64.urlsafe_b64decode(key_to_decode.encode())
                
                # Asegurarse de que tenemos exactamente 32 bytes
                # Si hay más bytes, tomar solo los primeros 32
                if len(decoded_key) >= 32:
                    # Tomar exactamente los primeros 32 bytes
                    decoded_key = decoded_key[:32]
                else:
                    raise ValueError(
                        f"ENCRYPTION_KEY decodificada tiene tamaño insuficiente: {len(decoded_key)} bytes "
                        f"(esperado: 32 bytes). Longitud original: {len(env_key)} caracteres, "
                        f"después de limpiar: {len(env_key_clean)} caracteres"
                    )
                
                # Verificar que la clave es válida creando un objeto Fernet
                try:
                    Fernet(decoded_key)
                except Exception as fernet_error:
                    raise ValueError(f"ENCRYPTION_KEY no es una clave Fernet válida: {fernet_error}")
                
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
                        decoded_key = base64.urlsafe_b64decode(key_to_decode.encode())
                        
                        # Asegurarse de que tenemos exactamente 32 bytes
                        # Si hay más bytes, tomar solo los primeros 32
                        if len(decoded_key) >= 32:
                            # Tomar exactamente los primeros 32 bytes
                            decoded_key = decoded_key[:32]
                        else:
                            raise ValueError(
                                f"Clave decodificada tiene tamaño insuficiente: {len(decoded_key)} bytes "
                                f"(esperado: 32 bytes). Longitud original: {len(key_str)} caracteres, "
                                f"después de limpiar: {len(key_str_clean)} caracteres"
                            )
                        
                        # Verificar que la clave es válida creando un objeto Fernet
                        try:
                            Fernet(decoded_key)
                        except Exception as fernet_error:
                            raise ValueError(f"Clave en archivo no es una clave Fernet válida: {fernet_error}")
                        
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
            str: Clave en base64 para usar en ENCRYPTION_KEY
        """
        key = Fernet.generate_key()
        return base64.urlsafe_b64encode(key).decode()


def encrypt_value(value: str) -> str:
    """Función helper para encriptar un valor"""
    return CryptoManager.encrypt(value)


def decrypt_value(value: str) -> str:
    """Función helper para desencriptar un valor"""
    return CryptoManager.decrypt(value)


def generate_encryption_key() -> str:
    """Función helper para generar una nueva clave"""
    return CryptoManager.generate_key()

