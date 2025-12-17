"""
Script para verificar que Celery esta usando la URL correcta del broker
y que puede conectarse con las credenciales correctas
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
    """Verifica la configuracion del broker de Celery"""
    print("=" * 70)
    print("VERIFICACION DE CONFIGURACION DEL BROKER DE CELERY")
    print("=" * 70)
    print()
    
    config = get_config()
    
    # Mostrar configuracion de RabbitMQ
    print("Configuracion de RabbitMQ desde config.json:")
    print(f"  Host: {config.rabbitmq_host}")
    print(f"  Port: {config.rabbitmq_port}")
    print(f"  Username: {config.rabbitmq_username}")
    print(f"  Password: {'*' * len(config.rabbitmq_password) if config.rabbitmq_password else '(vacio)'}")
    print(f"  VHost: {config.rabbitmq_vhost}")
    print()
    
    # Obtener URL del broker
    broker_url = config.rabbitmq_broker_url
    
    # Mostrar URL sin contraseña
    broker_url_display = broker_url
    if '@' in broker_url:
        parts = broker_url.split('@')
        auth_part = parts[0]
        if ':' in auth_part:
            broker_url_display = broker_url.replace(f":{config.rabbitmq_password}", ":****")
    
    print("URL del Broker generada:")
    print(f"  {broker_url_display}")
    print()
    
    # Verificar que el usuario en la URL es correcto
    if '@' in broker_url:
        url_parts = broker_url.split('://')[1].split('@')[0]
        if ':' in url_parts:
            url_username = url_parts.split(':')[0]
            print(f"Usuario en URL: {url_username}")
            if url_username != config.rabbitmq_username:
                print(f"[ERROR] Usuario en URL ({url_username}) no coincide con configurado ({config.rabbitmq_username})")
                return 1
            else:
                print("[OK] Usuario en URL coincide con configuracion")
    else:
        print("[ERROR] URL del broker no contiene credenciales (@)")
        return 1
    
    print()
    
    # Crear instancia de Celery igual que en tasks.py
    print("Creando instancia de Celery...")
    celery_app = Celery(
        'meetings',
        broker=broker_url,
        backend=config.redis_backend_url
    )
    
    # Configurar igual que en tasks.py
    celery_app.conf.broker_url = broker_url
    celery_app.conf.broker = broker_url
    celery_app.conf.result_backend = config.redis_backend_url
    celery_app.set_default()
    
    # Verificar URL que Celery esta usando
    print()
    print("URL del broker en Celery:")
    actual_broker_url = celery_app.conf.broker_url
    actual_broker = celery_app.conf.broker
    
    if actual_broker_url:
        actual_display = actual_broker_url.replace(f":{config.rabbitmq_password}", ":****")
        print(f"  broker_url: {actual_display}")
    if actual_broker:
        actual_display2 = actual_broker.replace(f":{config.rabbitmq_password}", ":****")
        print(f"  broker: {actual_display2}")
    
    print()
    
    # Verificar usuario en la URL que Celery esta usando
    broker_to_check = actual_broker_url or actual_broker or broker_url
    if '@' in broker_to_check:
        url_parts = broker_to_check.split('://')[1].split('@')[0]
        if ':' in url_parts:
            celery_username = url_parts.split(':')[0]
            print(f"Usuario que Celery usara: {celery_username}")
            if celery_username != config.rabbitmq_username:
                print(f"[ERROR] Celery usara usuario incorrecto: {celery_username} (esperado: {config.rabbitmq_username})")
                return 1
            else:
                print(f"[OK] Celery usara el usuario correcto: {celery_username}")
    
    print()
    print("Intentando conectar Celery al broker...")
    try:
        with celery_app.connection() as conn:
            conn.ensure_connection(max_retries=3)
            print("[OK] Celery puede conectarse al broker correctamente")
            print()
            print("La configuracion es correcta y Celery deberia usar las credenciales correctas")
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





