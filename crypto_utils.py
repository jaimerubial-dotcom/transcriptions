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
            bytes: Clave de encriptación Fernet en base64 (44 bytes)
                   NOTA: Fernet() espera bytes en base64, no bytes raw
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
                
                # Fernet() espera bytes en base64 (44 bytes), no bytes raw (32 bytes)
                # Convertir la cadena base64 a bytes
                key_bytes_base64 = key_to_decode.encode('utf-8')
                
                # Verificar que tiene exactamente 44 bytes
                if len(key_bytes_base64) != 44:
                    raise ValueError(
                        f"ENCRYPTION_KEY tiene tamaño incorrecto: {len(key_bytes_base64)} bytes "
                        f"(esperado: exactamente 44 bytes en base64). "
                        f"Longitud original: {len(env_key)} caracteres, "
                        f"después de limpiar: {len(env_key_clean)} caracteres, "
                        f"cadena a decodificar: {len(key_to_decode)} caracteres"
                    )
                
                # Verificar que la clave es válida creando un objeto Fernet
                # Fernet() espera bytes en base64 (44 bytes)
                try:
                    Fernet(key_bytes_base64)
                except Exception as fernet_error:
                    raise ValueError(
                        f"ENCRYPTION_KEY no es una clave Fernet válida: {fernet_error}. "
                        f"La clave debe ser exactamente 44 bytes en base64."
                    )
                
                return key_bytes_base64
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
                        # Tiene el tamaño correcto, usar tal cual
                        key_to_decode = key_str_clean
                    elif len(key_str_clean) < 44:
                        # Muy corta, probablemente falta algo
                        raise ValueError(f"Clave en archivo parece estar incompleta. Longitud: {len(key_str_clean)} caracteres (esperado: 44)")
                    else:
                        # Más larga de lo esperado - el archivo tiene caracteres extra
                        # Esto puede pasar si se guardó incorrectamente (ej: se guardó dos veces)
                        # Intentar encontrar la clave válida de 44 caracteres dentro de la cadena
                        found_valid = False
                        key_to_decode = None
                        
                        # Buscar una subcadena de 44 caracteres que decodifique correctamente a 32 bytes
                        for i in range(len(key_str_clean) - 43):
                            candidate = key_str_clean[i:i+44]
                            try:
                                # Verificar que decodifica a 32 bytes
                                test_decoded = base64.urlsafe_b64decode(candidate.encode('utf-8'))
                                if len(test_decoded) == 32:
                                    # Verificar que es válida para Fernet
                                    Fernet(test_decoded)
                                    key_to_decode = candidate
                                    found_valid = True
                                    break
                            except:
                                continue
                        
                        if not found_valid:
                            # Si no se encuentra una clave válida, el archivo está corrupto
                            raise ValueError(
                                f"El archivo .encryption_key tiene {len(key_str_clean)} caracteres (esperado: 44) "
                                f"y no contiene una clave Fernet válida. "
                                f"Por favor, elimina el archivo y regenera la clave con: python generate_encryption_key.py"
                            )
                    
                    # Agregar padding solo si es necesario y la longitud no es múltiplo de 4
                    # Pero 44 ya es múltiplo de 4, así que no debería ser necesario
                    missing_padding = len(key_to_decode) % 4
                    if missing_padding:
                        key_to_decode += '=' * (4 - missing_padding)
                    
                    # Fernet() espera bytes en base64 (44 bytes), no bytes raw (32 bytes)
                    # Convertir la cadena base64 a bytes
                    try:
                        key_bytes_base64 = key_to_decode.encode('utf-8')
                        
                        # Verificar que tiene exactamente 44 bytes
                        if len(key_bytes_base64) != 44:
                            raise ValueError(
                                f"Clave en archivo tiene tamaño incorrecto: {len(key_bytes_base64)} bytes "
                                f"(esperado: exactamente 44 bytes en base64). "
                                f"Longitud original: {len(key_str)} caracteres, "
                                f"después de limpiar: {len(key_str_clean)} caracteres, "
                                f"cadena a decodificar: {len(key_to_decode)} caracteres"
                            )
                        
                        # Verificar que la clave es válida creando un objeto Fernet
                        # Fernet() espera bytes en base64 (44 bytes)
                        try:
                            Fernet(key_bytes_base64)
                        except Exception as fernet_error:
                            raise ValueError(
                                f"Clave en archivo no es una clave Fernet válida: {fernet_error}. "
                                f"La clave debe ser exactamente 44 bytes en base64."
                            )
                        
                        return key_bytes_base64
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
            new_key_bytes = Fernet.generate_key()
            
            # Fernet.generate_key() devuelve bytes en base64 (44 bytes)
            # Estos bytes ya están en formato base64 y pueden usarse directamente con Fernet()
            # Decodificar a string para guardarlos y mostrar
            new_key_str = new_key_bytes.decode('utf-8')
            
            # Verificar que tiene 44 caracteres
            if len(new_key_str) != 44:
                raise ValueError(f"Clave generada tiene {len(new_key_str)} caracteres, esperado 44")
            
            # Verificar que es válida (los bytes base64 deben ser válidos para Fernet)
            try:
                Fernet(new_key_bytes)
            except Exception as e:
                raise ValueError(f"Clave generada no es válida: {e}")
            
            # Guardar en archivo para referencia (NO hacer commit de este archivo)
            with open(key_file, 'wb') as f:
                # Escribir la clave en base64 como bytes (sin salto de línea)
                f.write(new_key_bytes)
            print(f"[INFO] Clave generada y guardada en: {key_file}")
            print(f"[INFO] Para usar esta clave, establece la variable de entorno:")
            print(f"[INFO]   ENCRYPTION_KEY={new_key_str}")
            return new_key_bytes
        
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
            # Capturar información detallada del error
            error_type = type(e).__name__
            error_msg = str(e) if str(e) else f"Error de tipo {error_type}"
            
            # Mensaje más específico para InvalidToken
            if error_type == "InvalidToken":
                raise ValueError(
                    f"Error desencriptando valor: La clave de encriptación actual no coincide con la clave "
                    f"que se usó para encriptar este valor. Esto puede pasar si:\n"
                    f"  - Se cambió la clave pero no se reencriptaron los valores\n"
                    f"  - Se está usando una clave diferente a la original\n"
                    f"  - El archivo .encryption_key o ENCRYPTION_KEY no es la clave correcta\n\n"
                    f"Solución: Si tienes la clave antigua, ejecuta 'python change_encryption_key.py' "
                    f"para reencriptar todos los valores con la nueva clave."
                )
            else:
                raise ValueError(
                    f"Error desencriptando valor: {error_msg} (tipo: {error_type}). "
                    f"Verifica que la clave de encriptación sea correcta y coincida con la usada para encriptar."
                )
    
    @classmethod
    def generate_key(cls) -> str:
        """
        Genera una nueva clave de encriptación Fernet
        
        Returns:
            str: Clave en base64 para usar en ENCRYPTION_KEY (exactamente 44 caracteres)
        """
        # Fernet.generate_key() devuelve bytes que son la clave en base64 URL-safe (44 bytes)
        # Estos bytes YA están en formato base64 y pueden usarse directamente con Fernet()
        key_bytes_base64 = Fernet.generate_key()
        
        # Decodificar los bytes a string UTF-8 para obtener la clave en base64 como string
        encoded = key_bytes_base64.decode('utf-8')
        
        # Verificar que tiene exactamente 44 caracteres
        if len(encoded) != 44:
            raise ValueError(
                f"La clave generada tiene {len(encoded)} caracteres, esperado exactamente 44. "
                f"Esto indica un problema con Fernet.generate_key(). Clave: {encoded}"
            )
        
        # Verificar que la clave es válida:
        # Fernet() espera bytes en base64, no bytes raw
        # Los bytes que devuelve generate_key() ya están en base64, así que los usamos directamente
        try:
            # Validar que los bytes base64 forman una clave Fernet válida
            # Fernet() espera bytes en base64 (44 bytes), no bytes raw (32 bytes)
            fernet_instance = Fernet(key_bytes_base64)
            
            # Hacer una prueba rápida de encriptación/desencriptación para asegurar que funciona
            test_data = b"test"
            encrypted = fernet_instance.encrypt(test_data)
            decrypted = fernet_instance.decrypt(encrypted)
            if decrypted != test_data:
                raise ValueError("La clave no puede encriptar/desencriptar correctamente")
                
        except Exception as e:
            raise ValueError(
                f"La clave generada no es válida: {e}. "
                f"Clave base64: {encoded} (longitud: {len(encoded)} caracteres)"
            )
        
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

