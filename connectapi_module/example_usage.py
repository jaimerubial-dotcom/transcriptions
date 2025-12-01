"""
Ejemplo de uso del módulo ConnectAPI
Muestra cómo obtener llamadas del día anterior y sus transcripciones
"""

from datetime import datetime, timedelta
from .client import ConnectAPIClient, load_config


def main():
    """Ejemplo de uso del cliente ConnectAPI"""
    
    # Cargar configuración
    # Asegúrate de tener un archivo connectapi_config.json con tus credenciales
    try:
        client = ConnectAPIClient()
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("\nPor favor, crea el archivo 'connectapi_config.json' con tus credenciales.")
        print("Puedes usar 'connectapi_config.json.example' como plantilla.")
        return
    
    print("=== Obteniendo llamadas del día anterior ===\n")
    
    try:
        # Obtener llamadas del día anterior
        calls_response = client.get_calls_yesterday(limit=10)
        
        print(f"Total de llamadas encontradas: {len(calls_response.get('data', []))}")
        print(f"Respuesta completa: {calls_response}\n")
        
        # Si hay llamadas, obtener detalles de la primera
        calls = calls_response.get('data', [])
        if calls:
            first_call = calls[0]
            call_id = first_call.get('id') or first_call.get('callId')
            
            if call_id:
                print(f"=== Obteniendo detalles de la llamada {call_id} ===\n")
                
                # Obtener detalles de la llamada
                call_details = client.get_call_by_id(call_id)
                print(f"Detalles de la llamada:\n{call_details}\n")
                
                # Obtener transcripción
                print(f"=== Obteniendo transcripción de la llamada {call_id} ===\n")
                try:
                    transcript = client.get_call_transcript(call_id)
                    print(f"Transcripción:\n{transcript}\n")
                except Exception as e:
                    print(f"Error al obtener transcripción: {e}\n")
                
                # Obtener información de la grabación
                print(f"=== Información de grabación para la llamada {call_id} ===\n")
                try:
                    # Nota: get_call_recording retorna bytes, así que solo mostramos que está disponible
                    print(f"La grabación está disponible. Usa download_call_recording() para descargarla.\n")
                except Exception as e:
                    print(f"Error al obtener información de grabación: {e}\n")
        else:
            print("No se encontraron llamadas del día anterior.")
    
    except Exception as e:
        print(f"Error al obtener llamadas: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

