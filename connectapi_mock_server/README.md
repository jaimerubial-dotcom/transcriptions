# ConnectAPI Mock Server

Servidor mock que simula exactamente la API de ConnectAPI, pero devuelve los audios generados localmente en lugar de conectarse al servidor real.

## Características

- ✅ **Endpoints idénticos** a ConnectAPI
- ✅ **Autenticación OAuth2** idéntica (client_credentials flow)
- ✅ **Mismos parámetros** y estructura de respuestas
- ✅ **Servir audios generados** desde la carpeta `audios/`
- ✅ **Intercambiable** solo cambiando la URL en la configuración

## Instalación

```bash
cd connectapi_mock_server
pip install -r requirements.txt
```

## Configuración

Edita `mock_config.json` para agregar credenciales:

```json
{
  "credentials": {
    "test_client": "test_secret",
    "tu_client_id": "tu_client_secret"
  }
}
```

## Uso

### Iniciar el servidor

```bash
python app.py
```

El servidor se iniciará en `http://localhost:5000`

### Configurar el cliente para usar el mock

Edita `connectapi_module/connectapi_config.json`:

```json
{
  "base_url": "http://localhost:5000",
  "client_id": "test_client",
  "client_secret": "test_secret",
  "token_url": "/oauth/token",
  "api_version": "v1",
  "timeout": 30,
  "verify_ssl": false
}
```

## Endpoints Disponibles

### Autenticación

- **POST** `/oauth/token`
  - Body: `grant_type=client_credentials&client_id=...&client_secret=...`
  - Response: `{access_token, token_type, expires_in, scope}`

### Llamadas

- **GET** `/v1/calls`
  - Query params: `startDate`, `endDate`, `limit`, `offset`
  - Response: `{data: [...], total, limit, offset}`

- **GET** `/v1/calls/<call_id>`
  - Response: Detalles completos de la llamada

- **GET** `/v1/calls/<call_id>/transcript`
  - Response: `{callId, transcript, language, confidence}`

- **GET** `/v1/calls/<call_id>/recording?format=mp4`
  - Response: Archivo de audio MP4/MP3

### Interacciones

- **GET** `/v1/interactions`
  - Similar a `/v1/calls`

### Búsqueda

- **GET** `/v1/calls/search?q=<query>&startDate=...&endDate=...`
  - Busca en transcripciones y títulos

### Health Check

- **GET** `/health`
  - Estado del servidor y número de archivos cargados

## Estructura de Datos Mock

Los datos mock se generan automáticamente basándose en los archivos de audio en la carpeta `audios/`:

- Cada archivo MP4 se convierte en una "llamada"
- El ID se genera a partir del hash del archivo
- La fecha se toma de la fecha de modificación del archivo
- La transcripción se genera según la categoría del archivo
- La grabación se sirve directamente desde el archivo

## Formato de Archivos de Audio

Los archivos deben seguir el formato:
```
{categoria}_{idioma}_{numero}_{titulo}.mp4
```

Ejemplo:
- `onboarding_en_01_New_Client_Onboarding_Investment.mp4`
- `transfers_es_01_Transferencia_Cliente_Nacional.mp4`

## Testing

Puedes probar el servidor con el cliente ConnectAPI cambiando solo la URL:

```python
from connectapi_module import ConnectAPIClient

# Usar servidor mock
client = ConnectAPIClient(config_path="connectapi_config_mock.json")

# Obtener llamadas (del día anterior por defecto)
calls = client.get_calls_yesterday()

# Obtener transcripción
transcript = client.get_call_transcript("call_abc123")

# Descargar grabación
client.download_call_recording("call_abc123", "output.mp4")
```

## Notas

- Los tokens OAuth2 expiran después de 1 hora
- Los datos se cachean en memoria (se recargan al reiniciar el servidor)
- El servidor es compatible con CORS para desarrollo frontend
- Los archivos de audio deben estar en `../audios/` relativo al servidor



