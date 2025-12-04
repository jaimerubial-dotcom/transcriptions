"""
Script para encriptar passwords y secrets en config.json
Uso: python encrypt_config.py
"""

import json
import sys
from typing import Optional
from pathlib import Path
from crypto_utils import CryptoManager, generate_encryption_key


def encrypt_config_file(config_path: Optional[Path] = None, interactive: bool = True):
    """
    Encripta los valores sensibles en config.json
    
    Args:
        config_path: Ruta al archivo config.json (opcional)
        interactive: Si es True, pregunta antes de encriptar valores existentes
    """
    if config_path is None:
        config_path = Path(__file__).parent / "config.json"
    
    if not config_path.exists():
        print(f"[ERROR] Archivo no encontrado: {config_path}")
        return False
    
    # Cargar configuración
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    modified = False
    
    # Encriptar singlestore.password
    if 'singlestore' in config and 'password' in config['singlestore']:
        password = config['singlestore']['password']
        if password and not password.startswith('ENCRYPTED:'):
            if interactive:
                response = input(f"¿Encriptar singlestore.password? (s/n): ")
                if response.lower() != 's':
                    print("  Saltado")
                    return False
            config['singlestore']['password'] = CryptoManager.encrypt(password)
            modified = True
            print("  [OK] singlestore.password encriptado")
    
    # Encriptar connectapi.client_secret
    if 'connectapi' in config and 'client_secret' in config['connectapi']:
        secret = config['connectapi']['client_secret']
        if secret and not secret.startswith('ENCRYPTED:'):
            if interactive:
                response = input(f"¿Encriptar connectapi.client_secret? (s/n): ")
                if response.lower() != 's':
                    print("  Saltado")
                    return False
            config['connectapi']['client_secret'] = CryptoManager.encrypt(secret)
            modified = True
            print("  [OK] connectapi.client_secret encriptado")
    
    # Encriptar mock_server.credentials
    if 'mock_server' in config and 'credentials' in config['mock_server']:
        credentials = config['mock_server']['credentials']
        if credentials and isinstance(credentials, dict):
            encrypted_creds = {}
            for client_id, client_secret in credentials.items():
                if client_secret and not client_secret.startswith('ENCRYPTED:'):
                    if interactive:
                        response = input(f"¿Encriptar mock_server.credentials['{client_id}']? (s/n): ")
                        if response.lower() != 's':
                            encrypted_creds[client_id] = client_secret
                            continue
                    encrypted_creds[client_id] = CryptoManager.encrypt(client_secret)
                    modified = True
                    print(f"  [OK] mock_server.credentials['{client_id}'] encriptado")
                else:
                    encrypted_creds[client_id] = client_secret
            config['mock_server']['credentials'] = encrypted_creds
    
    # Guardar si hubo cambios
    if modified:
        # Crear backup
        backup_path = config_path.with_suffix('.json.backup')
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"  [INFO] Backup creado: {backup_path}")
        
        # Guardar config encriptado
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"  [OK] Configuración encriptada guardada en: {config_path}")
        return True
    else:
        print("  [INFO] No hay valores para encriptar o ya están encriptados")
        return False


def main():
    """Función principal"""
    print("=" * 60)
    print("Encriptador de Configuración")
    print("=" * 60)
    print()
    
    # Verificar si existe clave de encriptación
    try:
        CryptoManager._get_encryption_key()
        print("[OK] Clave de encriptación encontrada")
    except ValueError as e:
        print(f"[ERROR] {e}")
        print()
        response = input("¿Generar una nueva clave de encriptación? (s/n): ")
        if response.lower() == 's':
            new_key = generate_encryption_key()
            print()
            print("=" * 60)
            print("NUEVA CLAVE DE ENCRIPTACIÓN GENERADA")
            print("=" * 60)
            print()
            print("IMPORTANTE: Guarda esta clave de forma segura.")
            print("Sin ella, NO podrás desencriptar los valores.")
            print()
            print("Opción 1: Variable de entorno (recomendado para producción)")
            print(f"  export ENCRYPTION_KEY={new_key}")
            print()
            print("Opción 2: Archivo .encryption_key (NO hacer commit)")
            print(f"  echo '{new_key}' > .encryption_key")
            print()
            print("Presiona Enter para continuar...")
            input()
        else:
            print("Abortando. Necesitas una clave de encriptación para continuar.")
            return
    
    print()
    encrypt_config_file(interactive=True)
    print()
    print("=" * 60)
    print("Proceso completado")
    print("=" * 60)


if __name__ == '__main__':
    from typing import Optional
    main()

