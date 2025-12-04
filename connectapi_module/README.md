# Módulo ConnectAPI - Nice ConnectAPI Integration

Módulo aislado para interactuar con la API de Nice ConnectAPI. Este módulo proporciona una interfaz completa para obtener credenciales de seguridad, consultar llamadas, obtener transcripciones y descargar grabaciones de audio.

## Características

- ✅ Autenticación OAuth2 automática con renovación de tokens
- ✅ Consulta de llamadas del día anterior
- ✅ Obtención de transcripciones de audio
- ✅ Descarga de grabaciones de audio
- ✅ Búsqueda de llamadas por texto
- ✅ MCP Server para integración con sistemas de IA
- ✅ Colección de Postman completa
- ✅ Configuración mediante archivo JSON

## Instalación

1. Instala las dependencias:

```bash
pip install -r requirements.txt
```

2. Copia el archivo de configuración de ejemplo y edítalo con tus credenciales:

```bash
cp connectapi_config.json.example connectapi_config.json
```

3. Edita `connectapi_config.json` con tus credenciales de Nice ConnectAPI:

```json
{
  "base_url": "https://api.nice.com/connectapi",
  "client_id": "tu_client_id",
  "client_secret": "tu_client_secret",
  "token_url": "/oauth/token",
  "api_version": "v1",
  "timeout": 30,
  "verify_ssl": true
}
```

## Uso Básico

### Obtener llamadas del día anterior

```python
from connectapi_module import ConnectAPIClient

# Inicializar el cliente (carga la configuración automáticamente)
client = ConnectAPIClient()

# Obtener todas las llamadas del día anterior
calls = client.get_calls_yesterday(limit=100)

print(f"Total de llamadas: {len(calls.get('data', []))}")
```

### Obtener transcripción de una llamada

```python
# Obtener detalles de una llamada específica
call_id = "12345"
call_details = client.get_call_by_id(call_id)

# Obtener la transcripción
transcript = client.get_call_transcript(call_id)
print(transcript)
```

### Descargar grabación de audio

```python
# Descargar la grabación de una llamada
output_path = "recording.mp3"
client.download_call_recording(call_id, output_path, format="mp3")
```

### Consultar llamadas con filtros de fecha

```python
from datetime import datetime, timedelta

# Obtener llamadas de los últimos 7 días
end_date = datetime.now()
start_date = end_date - timedelta(days=7)

calls = client.get_calls(
    start_date=start_date,
    end_date=end_date,
    limit=50
)
```

## MCP Server

El módulo incluye un servidor MCP (Model Context Protocol) que expone todos los métodos del API como herramientas que pueden ser utilizadas por sistemas de IA.

### Uso del MCP Server

```python
from connectapi_module.mcp_server import create_mcp_server

# Crear instancia del servidor
server = create_mcp_server()

# Obtener lista de herramientas disponibles
tools = await server.get_tools()

# Ejecutar una herramienta
result = await server.call_tool(
    "get_calls_yesterday",
    {"limit": 10}
)
```

## Colección de Postman

El archivo `postman_collection.json` contiene una colección completa de todos los endpoints del API que puedes importar directamente en Postman.

### Importar en Postman

1. Abre Postman
2. Click en "Import"
3. Selecciona el archivo `postman_collection.json`
4. Configura las variables de entorno:
   - `base_url`: URL base del API
   - `client_id`: Tu Client ID
   - `client_secret`: Tu Client Secret
   - `api_version`: Versión del API (generalmente "v1")

### Variables de Postman

Antes de usar la colección, asegúrate de configurar estas variables:

- `base_url`: URL base del servidor ConnectAPI
- `client_id`: Tu Client ID de OAuth2
- `client_secret`: Tu Client Secret de OAuth2
- `access_token`: Se llena automáticamente después de obtener el token

## Estructura del Módulo

```
connectapi_module/
├── __init__.py              # Exportaciones principales
├── config.py                # Manejo de configuración
├── auth.py                  # Autenticación OAuth2
├── client.py                # Cliente principal del API
├── mcp_server.py            # Servidor MCP
├── example_usage.py         # Ejemplos de uso
├── connectapi_config.json.example  # Plantilla de configuración
├── postman_collection.json  # Colección de Postman
├── requirements.txt         # Dependencias
└── README.md               # Esta documentación
```

## Métodos Disponibles

### ConnectAPIClient

- `get_calls(start_date, end_date, limit, offset, **filters)` - Obtiene lista de llamadas
- `get_calls_yesterday(limit)` - Obtiene llamadas del día anterior
- `get_call_by_id(call_id)` - Obtiene detalles de una llamada
- `get_call_transcript(call_id)` - Obtiene transcripción de una llamada
- `get_call_recording(call_id, format)` - Obtiene bytes de la grabación
- `download_call_recording(call_id, output_path, format)` - Descarga grabación a archivo
- `get_interactions(start_date, end_date, limit, **filters)` - Obtiene interacciones
- `search_calls(query, start_date, end_date)` - Busca llamadas por texto

## Manejo de Errores

El módulo maneja automáticamente:

- Renovación de tokens expirados
- Errores de autenticación
- Errores de conexión
- Validación de configuración

## Ejemplo Completo

Ver `example_usage.py` para un ejemplo completo de cómo usar el módulo para obtener llamadas del día anterior y procesar sus transcripciones.

## Notas

- El módulo está completamente aislado de la aplicación principal
- Todas las credenciales se cargan desde un archivo de configuración
- Los tokens OAuth2 se renuevan automáticamente cuando expiran
- El módulo es compatible con Python 3.7+

## Soporte

Para más información sobre la API de Nice ConnectAPI, consulta la documentación oficial en el PDF `ConnectAPI_Developer's_Guide.pdf`.



