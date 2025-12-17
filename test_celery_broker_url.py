"""
Script para verificar que Celery esta usando la URL correcta del broker
"""

import sys
from pathlib import Path

# Agregar el directorio raiz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from config import get_config
from celery import Celery

def main():
    """Verifica la URL del broker que usa Celery"""
    print("=" * 70)
    print("VERIFICACION DE URL DEL BROKER PARA CELERY")
    print("=" * 70)
    print()
    
    config = get_config()
    
    # Obtener la URL del broker
    broker_url = config.rabbitmq_broker_url
    
    print("Configuracion de RabbitMQ:")
    print(f"  Host: {config.rabbitmq_host}")
    print(f"  Port: {config.rabbitmq_port}")
    print(f"  Username: {config.rabbitmq_username}")
    print(f"  Password: {'*' * len(config.rabbitmq_password) if config.rabbitmq_password else '(vacio)'}")
    print(f"  VHost: {config.rabbitmq_vhost}")
    print()
    
    # Mostrar URL sin contraseña
    broker_url_display = broker_url
    if '@' in broker_url:
        parts = broker_url.split('@')
        auth_part = parts[0]
        if ':' in auth_part:
            broker_url_display = broker_url.replace(f":{config.rabbitmq_password}", ":****")
    
    print("URL del Broker (sin mostrar contraseña):")
    print(f"  {broker_url_display}")
    print()
    
    # Crear instancia de Celery igual que en tasks.py
    print("Creando instancia de Celery...")
    celery_app = Celery(
        'meetings',
        backend=config.redis_backend_url,
        broker=broker_url
    )
    
    # Configurar igual que en tasks.py
    celery_app.conf.update(
        broker_url=broker_url,
        result_backend=config.redis_backend_url,
        broker_connection_retry_on_startup=True,
        broker_connection_retry=True,
        broker_connection_max_retries=10
    )
    
    # Verificar la URL que Celery esta usando
    print("URL del broker en Celery:")
    celery_broker_url = celery_app.conf.broker_url
    celery_broker_url_display = celery_broker_url
    if '@' in celery_broker_url:
        parts = celery_broker_url.split('@')
        auth_part = parts[0]
        if ':' in auth_part:
            celery_broker_url_display = celery_broker_url.replace(f":{config.rabbitmq_password}", ":****")
    
    print(f"  {celery_broker_url_display}")
    print()
    
    # Comparar URLs
    if broker_url == celery_broker_url:
        print("[OK] Las URLs coinciden")
    else:
        print("[WARNING] Las URLs NO coinciden!")
        print(f"  Original: {broker_url_display}")
        print(f"  Celery:   {celery_broker_url_display}")
    
    print()
    print("Intentando conectar Celery al broker...")
    try:
        # Intentar obtener la conexion
        with celery_app.connection() as conn:
            conn.ensure_connection(max_retries=3)
            print("[OK] Celery puede conectarse al broker correctamente")
            return 0
    except Exception as e:
        print(f"[ERROR] Celery no puede conectarse: {e}")
        print()
        print("Detalles del error:")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] Cancelado por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)





