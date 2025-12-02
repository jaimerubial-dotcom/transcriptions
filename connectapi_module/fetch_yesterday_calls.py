#!/usr/bin/env python3
"""
Script para obtener todas las llamadas del día anterior desde ConnectAPI
Este script puede ejecutarse de forma independiente o ser integrado en la aplicación principal
"""

import sys
import json
from pathlib import Path
from datetime import datetime

# Agregar el directorio padre al path para importar el módulo
sys.path.insert(0, str(Path(__file__).parent.parent))

from connectapi_module import ConnectAPIClient, load_config


def main():
    """Obtiene todas las llamadas del día anterior y muestra información básica"""
    
    print("=" * 60)
    print("ConnectAPI - Obteniendo llamadas del día anterior")
    print("=" * 60)
    print()
    
    try:
        # Cargar configuración
        print("Cargando configuración...")
        client = ConnectAPIClient()
        print("[OK] Configuración cargada correctamente")
        print()
        
        # Obtener llamadas del día anterior
        print("Obteniendo llamadas del día anterior...")
        response = client.get_calls_yesterday(limit=1000)  # Límite alto para obtener todas
        
        # Procesar respuesta
        calls = response.get('data', []) or response.get('calls', []) or []
        
        print(f"[OK] Se encontraron {len(calls)} llamadas del día anterior")
        print()
        
        if not calls:
            print("No se encontraron llamadas para procesar.")
            return
        
        # Mostrar información de cada llamada
        print("Resumen de llamadas:")
        print("-" * 60)
        
        for idx, call in enumerate(calls, 1):
            call_id = call.get('id') or call.get('callId') or call.get('interactionId', 'N/A')
            start_time = call.get('startTime') or call.get('startDateTime') or call.get('timestamp', 'N/A')
            duration = call.get('duration') or call.get('callDuration', 'N/A')
            direction = call.get('direction') or call.get('callDirection', 'N/A')
            
            print(f"\n{idx}. Llamada ID: {call_id}")
            print(f"   Inicio: {start_time}")
            print(f"   Duración: {duration}")
            print(f"   Dirección: {direction}")
        
        print()
        print("-" * 60)
        print(f"Total: {len(calls)} llamadas")
        print()
        
        # Opción para guardar resultados en JSON
        output_file = Path(__file__).parent / "yesterday_calls.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                'fetch_date': datetime.now().isoformat(),
                'total_calls': len(calls),
                'calls': calls
            }, f, indent=2, default=str)
        
        print(f"[OK] Resultados guardados en: {output_file}")
        print()
        print("=" * 60)
        print("Proceso completado exitosamente")
        print("=" * 60)
        
    except FileNotFoundError as e:
        print(f"[ERROR] Error: {e}")
        print()
        print("Por favor, crea el archivo 'connectapi_config.json' con tus credenciales.")
        print("Puedes usar 'connectapi_config.json.example' como plantilla.")
        sys.exit(1)
    
    except Exception as e:
        print(f"[ERROR] Error al obtener llamadas: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()


