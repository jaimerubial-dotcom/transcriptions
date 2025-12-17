"""
Script para probar la conexion a RabbitMQ con las credenciales configuradas
"""

import sys
from pathlib import Path

# Agregar el directorio raiz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from config import get_config

def test_rabbitmq_connection():
    """Prueba la conexion a RabbitMQ usando pika"""
    try:
        import pika
    except ImportError:
        print("[ERROR] pika no esta instalado")
        print("  Instala con: pip install pika")
        return False
    
    config = get_config()
    
    print("=" * 70)
    print("PRUEBA DE CONEXION A RABBITMQ")
    print("=" * 70)
    print()
    print("Configuracion:")
    print(f"  Host: {config.rabbitmq_host}")
    print(f"  Port: {config.rabbitmq_port}")
    print(f"  Username: {config.rabbitmq_username}")
    print(f"  Password: {'*' * len(config.rabbitmq_password) if config.rabbitmq_password else '(vacio)'}")
    print(f"  VHost: {config.rabbitmq_vhost}")
    print()
    
    # Construir parametros de conexion
    credentials = pika.PlainCredentials(
        config.rabbitmq_username,
        config.rabbitmq_password
    )
    
    parameters = pika.ConnectionParameters(
        host=config.rabbitmq_host,
        port=config.rabbitmq_port,
        virtual_host=config.rabbitmq_vhost,
        credentials=credentials,
        connection_attempts=3,
        retry_delay=2
    )
    
    print("Intentando conectar a RabbitMQ...")
    try:
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()
        
        print("[OK] Conexion exitosa a RabbitMQ!")
        print()
        
        # Probar operaciones basicas
        print("Probando operaciones basicas...")
        
        # Declarar una cola temporal para prueba
        test_queue = 'test_connection_queue'
        channel.queue_declare(queue=test_queue, durable=False, auto_delete=True)
        print(f"  [OK] Cola '{test_queue}' declarada correctamente")
        
        # Publicar un mensaje de prueba
        channel.basic_publish(
            exchange='',
            routing_key=test_queue,
            body='Test message'
        )
        print("  [OK] Mensaje publicado correctamente")
        
        # Consumir el mensaje
        method_frame, header_frame, body = channel.basic_get(queue=test_queue, auto_ack=True)
        if method_frame:
            print(f"  [OK] Mensaje consumido correctamente: {body.decode()}")
        
        # Eliminar la cola de prueba
        channel.queue_delete(queue=test_queue)
        print(f"  [OK] Cola de prueba eliminada")
        
        # Cerrar conexion
        connection.close()
        print()
        print("[OK] Todas las pruebas pasaron correctamente")
        print()
        print("Las credenciales son validas y tienes permisos para:")
        print("  - Conectar al servidor")
        print("  - Declarar colas")
        print("  - Publicar mensajes")
        print("  - Consumir mensajes")
        print("  - Eliminar colas")
        
        return True
        
    except pika.exceptions.ProbableAuthenticationError as e:
        print(f"[ERROR] Error de autenticacion: {e}")
        print()
        print("Posibles causas:")
        print("  - Usuario o contrasena incorrectos")
        print("  - El usuario no existe en RabbitMQ")
        print()
        print("Solucion:")
        print("  1. Verifica las credenciales en config.json")
        print("  2. Ejecuta: python update_rabbitmq_password.py")
        return False
        
    except pika.exceptions.ProbableAccessDeniedError as e:
        print(f"[ERROR] Acceso denegado: {e}")
        print()
        print("Posibles causas:")
        print("  - El usuario no tiene permisos en el vhost")
        print("  - El vhost no existe")
        print()
        print("Solucion:")
        print("  1. Verifica que el usuario tenga permisos en el vhost")
        print("  2. Verifica que el vhost exista")
        return False
        
    except pika.exceptions.AMQPConnectionError as e:
        print(f"[ERROR] Error de conexion: {e}")
        print()
        print("Posibles causas:")
        print("  - RabbitMQ no esta corriendo")
        print("  - Host o puerto incorrectos")
        print("  - Firewall bloqueando la conexion")
        print()
        print("Solucion:")
        print("  1. Verifica que RabbitMQ este corriendo")
        print("  2. Verifica el host y puerto en config.json")
        return False
        
    except Exception as e:
        print(f"[ERROR] Error inesperado: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """Funcion principal"""
    success = test_rabbitmq_connection()
    return 0 if success else 1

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





