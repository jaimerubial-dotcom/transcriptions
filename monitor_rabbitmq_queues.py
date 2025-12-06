"""
Script para monitorear las colas de RabbitMQ y los workers de Celery.

Este script muestra:
- Colas de RabbitMQ y número de mensajes en cada una
- Workers de Celery activos
- Estadísticas de procesamiento

Uso:
    python monitor_rabbitmq_queues.py              # Una vez
    python monitor_rabbitmq_queues.py --watch      # Actualización continua
    python monitor_rabbitmq_queues.py --watch 5    # Actualizar cada 5 segundos
"""

import sys
import time
import argparse
import subprocess
from pathlib import Path
from typing import Dict, List, Optional

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from config import get_config

try:
    import pika
    PIKA_AVAILABLE = True
except ImportError:
    PIKA_AVAILABLE = False
    print("[WARNING] pika no está instalado. Instala con: pip install pika")


def get_rabbitmq_connection():
    """Crea una conexión a RabbitMQ usando la configuración centralizada"""
    if not PIKA_AVAILABLE:
        return None
    
    config = get_config()
    
    try:
        credentials = pika.PlainCredentials(
            config.rabbitmq_username,
            config.rabbitmq_password
        )
        parameters = pika.ConnectionParameters(
            host=config.rabbitmq_host,
            port=config.rabbitmq_port,
            virtual_host=config.rabbitmq_vhost,
            credentials=credentials
        )
        connection = pika.BlockingConnection(parameters)
        return connection
    except Exception as e:
        print(f"[ERROR] No se pudo conectar a RabbitMQ: {e}")
        return None


def get_queue_info(connection) -> Dict[str, Dict]:
    """
    Obtiene información de todas las colas de RabbitMQ
    
    Returns:
        Dict con información de cada cola: {queue_name: {messages: int, consumers: int, ...}}
    """
    if connection is None:
        return {}
    
    queue_info = {}
    
    try:
        channel = connection.channel()
        
        # Obtener todas las colas del vhost
        # Nota: pika no tiene un método directo para listar colas, usamos la API de gestión
        # Alternativamente, podemos usar las colas conocidas de Celery
        
        # Colas estándar de Celery
        celery_queues = [
            'celery',  # Cola por defecto
            'celery.priority',  # Si se usa prioridad
        ]
        
        # Intentar obtener información de cada cola
        for queue_name in celery_queues:
            try:
                method = channel.queue_declare(queue=queue_name, passive=True)
                queue_info[queue_name] = {
                    'messages': method.method.message_count,
                    'consumers': method.method.consumer_count,
                }
            except pika.exceptions.ChannelClosedByBroker:
                # La cola no existe, continuar
                continue
            except Exception as e:
                # Otro error, continuar
                continue
        
        # También intentar obtener todas las colas usando la API HTTP de gestión
        # (requiere requests y acceso a la API de gestión)
        try:
            import requests
            from requests.auth import HTTPBasicAuth
            
            config = get_config()
            mgmt_url = f"http://{config.rabbitmq_host}:15672/api/queues"
            
            # Intentar obtener colas vía API de gestión (si está habilitada)
            try:
                response = requests.get(
                    mgmt_url,
                    auth=HTTPBasicAuth(config.rabbitmq_username, config.rabbitmq_password),
                    timeout=5
                )
                if response.status_code == 200:
                    queues_data = response.json()
                    for queue in queues_data:
                        queue_name = queue.get('name', '')
                        if queue_name:
                            queue_info[queue_name] = {
                                'messages': queue.get('messages', 0),
                                'consumers': queue.get('consumers', 0),
                                'messages_ready': queue.get('messages_ready', 0),
                                'messages_unacknowledged': queue.get('messages_unacknowledged', 0),
                            }
            except Exception:
                # API de gestión no disponible o no accesible, continuar sin ella
                pass
        except ImportError:
            # requests no disponible
            pass
        
        channel.close()
        
    except Exception as e:
        print(f"[ERROR] Error al obtener información de colas: {e}")
    
    return queue_info


def get_celery_workers_info() -> Dict:
    """
    Obtiene información de los workers de Celery activos
    
    Returns:
        Dict con información de workers
    """
    workers_info = {
        'active_workers': [],
        'active_tasks': [],
        'registered_tasks': [],
        'stats': {}
    }
    
    try:
        # Obtener workers activos
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'inspect', 'active'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            # Parsear salida (formato puede variar)
            workers_info['active_workers'] = result.stdout.strip().split('\n')
        
        # Obtener tareas activas
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'inspect', 'active_queues'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            workers_info['active_queues'] = result.stdout.strip()
        
        # Obtener estadísticas
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'inspect', 'stats'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            workers_info['stats'] = result.stdout.strip()
        
        # Obtener workers registrados
        result = subprocess.run(
            ['celery', '-A', 'tasks', 'inspect', 'registered'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0 and result.stdout.strip():
            workers_info['registered_tasks'] = result.stdout.strip()
            
    except FileNotFoundError:
        print("[WARNING] Celery no está instalado o no está en el PATH")
    except subprocess.TimeoutExpired:
        print("[WARNING] Timeout al obtener información de Celery")
    except Exception as e:
        print(f"[WARNING] Error al obtener información de Celery: {e}")
    
    return workers_info


def display_queue_info(queue_info: Dict[str, Dict], workers_info: Dict):
    """Muestra la información de colas y workers en formato legible"""
    print("=" * 80)
    print("MONITOR DE COLAS RABBITMQ Y WORKERS CELERY")
    print("=" * 80)
    print()
    
    # Información de RabbitMQ
    print("COLAS DE RABBITMQ:")
    print("-" * 80)
    if queue_info:
        print(f"{'Cola':<30} {'Mensajes':<15} {'Consumidores':<15} {'Listos':<10} {'Sin ACK':<10}")
        print("-" * 80)
        for queue_name, info in sorted(queue_info.items()):
            messages = info.get('messages', 0)
            consumers = info.get('consumers', 0)
            messages_ready = info.get('messages_ready', messages)
            messages_unack = info.get('messages_unacknowledged', 0)
            
            # Color/indicador según el número de mensajes
            status = ""
            if messages > 100:
                status = " [ALTO]"
            elif messages > 50:
                status = " [MEDIO]"
            elif messages > 0:
                status = " [OK]"
            else:
                status = " [VACIO]"
            
            print(f"{queue_name:<30} {messages:<15} {consumers:<15} {messages_ready:<10} {messages_unack:<10}{status}")
    else:
        print("  No se encontraron colas o no se pudo conectar a RabbitMQ")
    print()
    
    # Información de Workers
    print("WORKERS DE CELERY:")
    print("-" * 80)
    if workers_info.get('active_workers'):
        print("Workers activos:")
        for worker in workers_info['active_workers']:
            if worker.strip():
                print(f"  - {worker.strip()}")
    else:
        print("  No hay workers activos")
    print()
    
    if workers_info.get('active_queues'):
        print("Colas activas de workers:")
        print(workers_info['active_queues'])
        print()
    
    if workers_info.get('stats'):
        print("Estadísticas de workers:")
        # Mostrar solo las primeras líneas para no saturar
        stats_lines = workers_info['stats'].split('\n')[:20]
        for line in stats_lines:
            print(f"  {line}")
        if len(workers_info['stats'].split('\n')) > 20:
            print("  ... (más líneas disponibles)")
        print()
    
    print("=" * 80)


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Monitorea colas de RabbitMQ y workers de Celery'
    )
    parser.add_argument(
        '--watch',
        action='store_true',
        help='Actualizar continuamente (modo watch)'
    )
    parser.add_argument(
        '--interval',
        type=int,
        default=5,
        help='Intervalo en segundos para modo watch (default: 5)'
    )
    
    args = parser.parse_args()
    
    if not PIKA_AVAILABLE:
        print("[ERROR] pika no está instalado.")
        print("        Instala con: pip install pika")
        return 1
    
    try:
        if args.watch:
            print(f"[INFO] Modo watch activado (actualizando cada {args.interval} segundos)")
            print("[INFO] Presiona Ctrl+C para salir")
            print()
            
            while True:
                # Limpiar pantalla (funciona en Linux/Unix y Windows)
                import os
                os.system('cls' if os.name == 'nt' else 'clear')
                
                # Conectar a RabbitMQ
                connection = get_rabbitmq_connection()
                
                # Obtener información
                queue_info = get_queue_info(connection)
                workers_info = get_celery_workers_info()
                
                # Mostrar información
                display_queue_info(queue_info, workers_info)
                
                # Cerrar conexión
                if connection:
                    connection.close()
                
                # Esperar antes de la siguiente actualización
                time.sleep(args.interval)
        else:
            # Modo una sola vez
            connection = get_rabbitmq_connection()
            
            if connection is None:
                print("[ERROR] No se pudo conectar a RabbitMQ")
                print("        Verifica la configuración en config.json")
                return 1
            
            # Obtener información
            queue_info = get_queue_info(connection)
            workers_info = get_celery_workers_info()
            
            # Mostrar información
            display_queue_info(queue_info, workers_info)
            
            # Cerrar conexión
            connection.close()
            
    except KeyboardInterrupt:
        print("\n\n[INFO] Monitoreo interrumpido por el usuario")
        return 0
    except Exception as e:
        print(f"\n[ERROR] Error durante el monitoreo: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
