"""
Script para verificar que la configuración de RabbitMQ se carga y desencripta correctamente
"""

import sys
from pathlib import Path

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from config import get_config

def main():
    """Verifica la configuración de RabbitMQ"""
    print("=" * 70)
    print("VERIFICACIÓN DE CONFIGURACIÓN RABBITMQ")
    print("=" * 70)
    print()
    
    try:
        config = get_config()
        
        print("Configuración de RabbitMQ:")
        print(f"  Host: {config.rabbitmq_host}")
        print(f"  Port: {config.rabbitmq_port}")
        print(f"  Username: {config.rabbitmq_username}")
        print(f"  Password: {'*' * len(config.rabbitmq_password) if config.rabbitmq_password else '(vacío)'}")
        print(f"  VHost: {config.rabbitmq_vhost}")
        print()
        
        print("URL del Broker (sin mostrar contraseña):")
        broker_url = config.rabbitmq_broker_url
        # Ocultar contraseña en la URL
        if '@' in broker_url:
            parts = broker_url.split('@')
            auth_part = parts[0].split('://')[1]
            if ':' in auth_part:
                username = auth_part.split(':')[0]
                broker_url_display = broker_url.replace(f":{config.rabbitmq_password}", ":****")
            else:
                broker_url_display = broker_url
        else:
            broker_url_display = broker_url
        print(f"  {broker_url_display}")
        print()
        
        print("Configuración de Redis:")
        print(f"  Host: {config.redis_host}")
        print(f"  Port: {config.redis_port}")
        print(f"  DB: {config.redis_db}")
        print()
        print(f"  Backend URL: {config.redis_backend_url}")
        print()
        
        # Verificar si la contraseña parece estar encriptada
        if config.rabbitmq_password.startswith('ENCRYPTED:'):
            print("[WARNING] La contraseña parece estar encriptada pero no se desencriptó")
            print("          Verifica que la clave de encriptación sea correcta")
            return 1
        elif not config.rabbitmq_password:
            print("[WARNING] La contraseña está vacía")
            return 1
        else:
            print("[OK] La configuración se cargó correctamente")
            print()
            print("Para encriptar la contraseña de RabbitMQ:")
            print("  1. Ejecuta: python generate_encryption_key.py (si no tienes clave)")
            print("  2. Ejecuta: python encrypt_config.py")
            print("  3. O edita config.json manualmente y agrega 'ENCRYPTED:' antes del valor")
            return 0
            
    except Exception as e:
        print(f"[ERROR] Error al cargar configuración: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == '__main__':
    sys.exit(main())





