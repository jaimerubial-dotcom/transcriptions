"""
Script de prueba para el servidor mock de ConnectAPI
Verifica que todos los endpoints funcionen correctamente
"""

import requests
import json
from datetime import datetime, timedelta

BASE_URL = "http://localhost:5000"

def test_oauth_token():
    """Prueba el endpoint de autenticación OAuth2"""
    print("1. Probando autenticación OAuth2...")
    
    response = requests.post(
        f"{BASE_URL}/oauth/token",
        data={
            'grant_type': 'client_credentials',
            'client_id': 'test_client',
            'client_secret': 'test_secret'
        },
        headers={'Content-Type': 'application/x-www-form-urlencoded'}
    )
    
    assert response.status_code == 200, f"Error en autenticación: {response.status_code}"
    data = response.json()
    assert 'access_token' in data, "No se recibió access_token"
    print(f"   ✓ Token obtenido: {data['access_token'][:20]}...")
    return data['access_token']


def test_get_calls(token):
    """Prueba obtener lista de llamadas"""
    print("2. Probando GET /v1/calls...")
    
    headers = {'Authorization': f'Bearer {token}'}
    
    # Obtener llamadas del día anterior
    yesterday = datetime.now() - timedelta(days=1)
    start_date = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    end_date = yesterday.replace(hour=23, minute=59, second=59, microsecond=999999)
    
    response = requests.get(
        f"{BASE_URL}/v1/calls",
        headers=headers,
        params={
            'startDate': start_date.isoformat(),
            'endDate': end_date.isoformat(),
            'limit': 10
        }
    )
    
    assert response.status_code == 200, f"Error obteniendo llamadas: {response.status_code}"
    data = response.json()
    assert 'data' in data, "No se recibió campo 'data'"
    print(f"   ✓ Llamadas obtenidas: {len(data['data'])}")
    
    if data['data']:
        return data['data'][0]['id']
    return None


def test_get_call_by_id(token, call_id):
    """Prueba obtener detalles de una llamada"""
    if not call_id:
        print("3. Saltando prueba (no hay llamadas disponibles)")
        return
    
    print(f"3. Probando GET /v1/calls/{call_id}...")
    
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(f"{BASE_URL}/v1/calls/{call_id}", headers=headers)
    
    assert response.status_code == 200, f"Error obteniendo llamada: {response.status_code}"
    data = response.json()
    assert 'id' in data, "No se recibió ID de llamada"
    print(f"   ✓ Detalles obtenidos para llamada: {data.get('title', 'N/A')}")
    return data


def test_get_transcript(token, call_id):
    """Prueba obtener transcripción"""
    if not call_id:
        print("4. Saltando prueba (no hay llamadas disponibles)")
        return
    
    print(f"4. Probando GET /v1/calls/{call_id}/transcript...")
    
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(f"{BASE_URL}/v1/calls/{call_id}/transcript", headers=headers)
    
    assert response.status_code == 200, f"Error obteniendo transcripción: {response.status_code}"
    data = response.json()
    assert 'transcript' in data, "No se recibió transcripción"
    print(f"   ✓ Transcripción obtenida ({len(data['transcript'])} caracteres)")
    return data


def test_get_recording(token, call_id):
    """Prueba obtener grabación"""
    if not call_id:
        print("5. Saltando prueba (no hay llamadas disponibles)")
        return
    
    print(f"5. Probando GET /v1/calls/{call_id}/recording...")
    
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(
        f"{BASE_URL}/v1/calls/{call_id}/recording",
        headers=headers,
        params={'format': 'mp4'}
    )
    
    assert response.status_code == 200, f"Error obteniendo grabación: {response.status_code}"
    assert len(response.content) > 0, "Grabación vacía"
    print(f"   ✓ Grabación obtenida ({len(response.content)} bytes)")
    return response.content


def test_search_calls(token):
    """Prueba búsqueda de llamadas"""
    print("6. Probando GET /v1/calls/search...")
    
    headers = {'Authorization': f'Bearer {token}'}
    response = requests.get(
        f"{BASE_URL}/v1/calls/search",
        headers=headers,
        params={'q': 'bank'}
    )
    
    assert response.status_code == 200, f"Error en búsqueda: {response.status_code}"
    data = response.json()
    assert 'data' in data, "No se recibió campo 'data'"
    print(f"   ✓ Búsqueda completada: {len(data['data'])} resultados")
    return data


def test_health():
    """Prueba health check"""
    print("7. Probando GET /health...")
    
    response = requests.get(f"{BASE_URL}/health")
    
    assert response.status_code == 200, f"Error en health check: {response.status_code}"
    data = response.json()
    assert 'status' in data, "No se recibió status"
    print(f"   ✓ Health check: {data['status']} ({data.get('audio_files_loaded', 0)} archivos)")
    return data


def main():
    """Ejecuta todas las pruebas"""
    print("=" * 60)
    print("Pruebas del Servidor Mock de ConnectAPI")
    print("=" * 60)
    print()
    
    try:
        # Verificar que el servidor esté corriendo
        test_health()
        print()
        
        # Obtener token
        token = test_oauth_token()
        print()
        
        # Probar endpoints
        call_id = test_get_calls(token)
        print()
        
        if call_id:
            test_get_call_by_id(token, call_id)
            print()
            
            test_get_transcript(token, call_id)
            print()
            
            test_get_recording(token, call_id)
            print()
        
        test_search_calls(token)
        print()
        
        print("=" * 60)
        print("✓ Todas las pruebas pasaron exitosamente!")
        print("=" * 60)
        
    except requests.exceptions.ConnectionError:
        print("✗ Error: No se puede conectar al servidor.")
        print("  Asegúrate de que el servidor esté corriendo en http://localhost:5000")
        print("  Ejecuta: python connectapi_mock_server/app.py")
    except AssertionError as e:
        print(f"✗ Error en prueba: {e}")
    except Exception as e:
        print(f"✗ Error inesperado: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

