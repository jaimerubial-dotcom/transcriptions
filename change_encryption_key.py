"""
Script para cambiar la clave de encriptaci?n en todos los archivos que la utilizan

Este script:
1. Desencripta todos los valores encriptados con la clave antigua
2. Genera una nueva clave de encriptaci?n
3. Reencripta todos los valores con la nueva clave
4. Actualiza la clave en variable de entorno y/o archivo .encryption_key

Uso: python change_encryption_key.py
"""

import json
import os
import base64
import sys
from pathlib import Path
from typing import Optional, Dict, Any
from cryptography.fernet import Fernet
from crypto_utils import CryptoManager


class EncryptionKeyChanger:
    """Clase para cambiar la clave de encriptaci?n"""
    
    def __init__(self, root_dir: Optional[Path] = None):
        if root_dir is None:
            root_dir = Path(__file__).parent
        self.root_dir = root_dir
        self.old_key: Optional[bytes] = None
        self.new_key: Optional[bytes] = None
        self.new_key_base64: Optional[str] = None
        self.config_path = root_dir / "config.json"
        self.key_file = root_dir / ".encryption_key"
    
    def _get_old_encryption_key(self) -> bytes:
        """
        Obtiene la clave de encriptación actual desde variable de entorno o archivo
        Usa CryptoManager para garantizar que usa exactamente la misma lógica que el resto del sistema
        
        Returns:
            bytes: Clave de encriptación Fernet actual
        """
        try:
            # Usar CryptoManager para obtener la clave - esto garantiza compatibilidad total
            return CryptoManager._get_encryption_key()
        except ValueError as e:
            # Si falla, proporcionar un mensaje de error más descriptivo
            raise ValueError(
                f"No se pudo obtener la clave de encriptación actual: {e}. "
                "Verifica que el archivo .encryption_key existe y contiene una clave válida, "
                "o que la variable de entorno ENCRYPTION_KEY está configurada correctamente."
            )
    
    def _decrypt_with_old_key(self, encrypted_value: str) -> str:
        """
        Desencripta un valor usando la clave antigua
        
        Args:
            encrypted_value: Valor encriptado (con prefijo ENCRYPTED:)
            
        Returns:
            str: Valor desencriptado
        """
        if not encrypted_value or not encrypted_value.startswith('ENCRYPTED:'):
            return encrypted_value
        
        try:
            # Verificar que tenemos una clave válida
            if self.old_key is None:
                raise ValueError("La clave antigua no ha sido cargada")
            
            # Fernet() espera bytes en base64 (44 bytes), no bytes raw (32 bytes)
            # CryptoManager._get_encryption_key() devuelve bytes en base64 (44 bytes)
            # Verificar que la clave tiene el tamaño correcto (44 bytes en base64)
            if len(self.old_key) != 44:
                raise ValueError(
                    f"La clave antigua tiene un tamaño inválido: {len(self.old_key)} bytes "
                    f"(esperado: 44 bytes en base64). "
                    f"Si la clave tiene 32 bytes, está en formato raw y necesita convertirse a base64."
                )
            
            encrypted_data = encrypted_value.replace('ENCRYPTED:', '')
            encrypted_bytes = base64.urlsafe_b64decode(encrypted_data.encode())
            # Fernet() espera bytes en base64 (44 bytes)
            fernet = Fernet(self.old_key)
            decrypted = fernet.decrypt(encrypted_bytes)
            return decrypted.decode()
        except Exception as e:
            # Proporcionar información de debug útil
            key_info = f"Tamaño clave: {len(self.old_key) if self.old_key else 'None'} bytes"
            error_msg = str(e) if e else "Error desconocido"
            raise ValueError(f"Error desencriptando valor con clave antigua: {error_msg}. {key_info}")
    
    def _encrypt_with_new_key(self, value: str) -> str:
        """
        Encripta un valor usando la nueva clave
        
        Args:
            value: Valor a encriptar
            
        Returns:
            str: Valor encriptado (con prefijo ENCRYPTED:)
        """
        if not value:
            return value
        
        fernet = Fernet(self.new_key)
        encrypted = fernet.encrypt(value.encode())
        return f"ENCRYPTED:{base64.urlsafe_b64encode(encrypted).decode()}"
    
    def _find_encrypted_values(self, data: Any, path: str = "") -> list:
        """
        Encuentra todos los valores encriptados en una estructura de datos
        
        Args:
            data: Estructura de datos (dict, list, str, etc.)
            path: Ruta actual en la estructura (para logging)
            
        Returns:
            list: Lista de tuplas (ruta, valor_encriptado)
        """
        encrypted = []
        
        if isinstance(data, dict):
            for key, value in data.items():
                current_path = f"{path}.{key}" if path else key
                if isinstance(value, str) and value.startswith('ENCRYPTED:'):
                    encrypted.append((current_path, value))
                else:
                    encrypted.extend(self._find_encrypted_values(value, current_path))
        elif isinstance(data, list):
            for i, item in enumerate(data):
                current_path = f"{path}[{i}]"
                encrypted.extend(self._find_encrypted_values(item, current_path))
        elif isinstance(data, str) and data.startswith('ENCRYPTED:'):
            encrypted.append((path, data))
        
        return encrypted
    
    def _update_encrypted_values(self, data: Any, decrypted_values: Dict[str, str], current_path: str = "") -> Any:
        """
        Actualiza los valores encriptados en una estructura de datos
        
        Args:
            data: Estructura de datos original
            decrypted_values: Diccionario con valores desencriptados {ruta: valor_desencriptado}
            current_path: Ruta actual en la estructura (para matching)
            
        Returns:
            Estructura de datos actualizada
        """
        if isinstance(data, dict):
            result = {}
            for key, value in data.items():
                new_path = f"{current_path}.{key}" if current_path else key
                
                if isinstance(value, str) and value.startswith('ENCRYPTED:'):
                    # Buscar el valor desencriptado correspondiente por ruta exacta
                    if new_path in decrypted_values:
                        # Reencriptar con nueva clave
                        result[key] = self._encrypt_with_new_key(decrypted_values[new_path])
                    else:
                        result[key] = value
                elif isinstance(value, dict):
                    # Recursi?n para diccionarios anidados
                    result[key] = self._update_encrypted_values(value, decrypted_values, new_path)
                elif isinstance(value, list):
                    # Recursi?n para listas
                    result[key] = self._update_encrypted_values(value, decrypted_values, new_path)
                else:
                    result[key] = value
        elif isinstance(data, list):
            result = []
            for i, item in enumerate(data):
                new_path = f"{current_path}[{i}]"
                
                if isinstance(item, str) and item.startswith('ENCRYPTED:'):
                    # Buscar el valor desencriptado correspondiente por ruta exacta
                    if new_path in decrypted_values:
                        result.append(self._encrypt_with_new_key(decrypted_values[new_path]))
                    else:
                        result.append(item)
                else:
                    result.append(self._update_encrypted_values(item, decrypted_values, new_path))
        else:
            result = data
        
        return result
    
    def change_key(self, interactive: bool = True) -> bool:
        """
        Cambia la clave de encriptaci?n en todos los archivos
        
        Args:
            interactive: Si es True, pregunta antes de hacer cambios
            
        Returns:
            bool: True si el cambio fue exitoso
        """
        print("=" * 60)
        print("Cambio de Clave de Encriptaci?n")
        print("=" * 60)
        print()
        
        # 1. Obtener clave antigua
        print("[1/5] Obteniendo clave de encriptaci?n actual...")
        try:
            self.old_key = self._get_old_encryption_key()
            print(f"  [OK] Clave actual encontrada (tamaño: {len(self.old_key)} bytes)")
            # Verificar que la clave es válida intentando crear un objeto Fernet
            # Fernet() espera bytes en base64 (44 bytes)
            try:
                Fernet(self.old_key)
                print("  [OK] Clave válida para Fernet")
            except Exception as e:
                print(f"  [ERROR] La clave no es válida para Fernet: {e}")
                return False
        except ValueError as e:
            print(f"  [ERROR] {e}")
            return False
        
        # 2. Verificar que existe config.json
        if not self.config_path.exists():
            print(f"  [ERROR] Archivo no encontrado: {self.config_path}")
            return False
        
        # 3. Cargar config.json y encontrar valores encriptados
        print("[2/5] Analizando valores encriptados en config.json...")
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except Exception as e:
            print(f"  [ERROR] Error leyendo config.json: {e}")
            return False
        
        encrypted_values = self._find_encrypted_values(config)
        
        if not encrypted_values:
            print("  [INFO] No se encontraron valores encriptados en config.json")
            print("  [INFO] No hay nada que cambiar")
            return False
        
        print(f"  [OK] Se encontraron {len(encrypted_values)} valor(es) encriptado(s):")
        for path, _ in encrypted_values:
            print(f"    - {path}")
        
        # 4. Desencriptar valores con clave antigua
        print()
        print("[3/5] Desencriptando valores con clave antigua...")
        decrypted_values = {}
        try:
            for path, encrypted_value in encrypted_values:
                decrypted = self._decrypt_with_old_key(encrypted_value)
                decrypted_values[path] = decrypted
                print(f"  [OK] Desencriptado: {path}")
        except Exception as e:
            print(f"  [ERROR] Error desencriptando: {e}")
            return False
        
        # 5. Generar nueva clave
        print()
        print("[4/5] Generando nueva clave de encriptaci?n...")
        # Fernet.generate_key() devuelve bytes en base64 (44 bytes)
        self.new_key = Fernet.generate_key()
        # Decodificar a string para mostrar y guardar
        self.new_key_base64 = self.new_key.decode('utf-8')
        print("  [OK] Nueva clave generada")
        
        # 6. Reencriptar valores con nueva clave
        print()
        print("[5/5] Reencriptando valores con nueva clave...")
        try:
            updated_config = self._update_encrypted_values(config, decrypted_values, "")
            for path, _ in encrypted_values:
                print(f"  [OK] Reencriptado: {path}")
        except Exception as e:
            print(f"  [ERROR] Error reencriptando: {e}")
            return False
        
        # 7. Mostrar resumen y pedir confirmaci?n
        print()
        print("=" * 60)
        print("RESUMEN DEL CAMBIO")
        print("=" * 60)
        print()
        print(f"Valores que se actualizar?n: {len(encrypted_values)}")
        print()
        print("Nueva clave de encriptaci?n:")
        print(f"  {self.new_key_base64}")
        print()
        print("IMPORTANTE:")
        print("  - Guarda esta nueva clave de forma segura")
        print("  - Sin esta clave, NO podr?s desencriptar los valores")
        print()
        
        if interactive:
            response = input("?Continuar con el cambio de clave? (s/n): ")
            if response.lower() != 's':
                print("Operaci?n cancelada.")
                return False
        
        # 8. Crear backup de config.json
        print()
        print("Creando backup de config.json...")
        backup_path = self.config_path.with_suffix('.json.backup')
        try:
            with open(backup_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            print(f"  [OK] Backup creado: {backup_path}")
        except Exception as e:
            print(f"  [ERROR] Error creando backup: {e}")
            return False
        
        # 9. Guardar config.json actualizado
        print()
        print("Guardando config.json actualizado...")
        try:
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(updated_config, f, indent=2, ensure_ascii=False)
            print(f"  [OK] config.json actualizado")
        except Exception as e:
            print(f"  [ERROR] Error guardando config.json: {e}")
            return False
        
        # 10. Actualizar clave en archivo .encryption_key
        print()
        print("Actualizando archivo .encryption_key...")
        try:
            with open(self.key_file, 'wb') as f:
                # Escribir sin salto de l?nea para evitar problemas entre Windows y Linux
                f.write(self.new_key_base64.encode())
            print(f"  [OK] Archivo .encryption_key actualizado")
        except Exception as e:
            print(f"  [WARNING] Error actualizando .encryption_key: {e}")
            print("  [INFO] Puedes actualizarlo manualmente m?s tarde")
        
        # 11. Mostrar instrucciones para variable de entorno
        print()
        print("=" * 60)
        print("ACTUALIZACI?N DE VARIABLE DE ENTORNO")
        print("=" * 60)
        print()
        print("Si usas variable de entorno ENCRYPTION_KEY, actual?zala con:")
        print()
        print("Linux/Mac:")
        print(f'  export ENCRYPTION_KEY="{self.new_key_base64}"')
        print()
        print("Windows PowerShell:")
        print(f'  $env:ENCRYPTION_KEY="{self.new_key_base64}"')
        print()
        print("Windows CMD:")
        print(f'  set ENCRYPTION_KEY={self.new_key_base64}')
        print()
        
        print("=" * 60)
        print("Cambio de clave completado exitosamente")
        print("=" * 60)
        
        return True


def main():
    """Funci?n principal"""
    try:
        changer = EncryptionKeyChanger()
        success = changer.change_key(interactive=True)
        if not success:
            sys.exit(1)
    except KeyboardInterrupt:
        print()
        print("Operaci?n cancelada por el usuario.")
        sys.exit(1)
    except Exception as e:
        print(f"[ERROR] Error inesperado: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()

