# Integración de vLLM en Meetings

Este documento explica cómo usar vLLM en lugar de Ollama para el procesamiento de audios con Celery.

## Descripción

Se ha integrado soporte para vLLM (servidor LLM de alto rendimiento) como alternativa a Ollama. vLLM ofrece:
- **Mayor rendimiento**: Optimizado para GPUs con mejor throughput
- **API compatible con OpenAI**: Usa el mismo formato que OpenAI
- **Mejor escalabilidad**: Maneja múltiples peticiones concurrentes eficientemente

## Configuración

### 1. Configurar vLLM en `config.json`

Agrega la siguiente sección a tu `config.json`:

```json
{
  "vllm": {
    "enabled": true,
    "url": "http://localhost:8000/v1/chat/completions",
    "model": "Llama-3.3-70B-Instruct-FP8",
    "timeout": 300
  }
}
```

O si usas vLLM a través de Nginx:

```json
{
  "vllm": {
    "enabled": true,
    "url": "https://localhost/vllm/v1/chat/completions",
    "model": "Llama-3.3-70B-Instruct-FP8",
    "timeout": 300
  }
}
```

### 2. Variables de Entorno (Alternativa)

También puedes configurar vLLM usando variables de entorno:

```bash
export USE_VLLM=true
export VLLM_API_URL=http://localhost:8000/v1/chat/completions
export VLLM_MODEL=Llama-3.3-70B-Instruct-FP8
export VLLM_TIMEOUT=300
```

### 3. Verificar que vLLM esté corriendo

```bash
# Verificar que vLLM responde
curl http://localhost:8000/v1/models

# O a través de Nginx
curl https://localhost/vllm/v1/models
```

## Uso

Una vez configurado, el sistema automáticamente usará vLLM en lugar de Ollama para:
- **Generación de resúmenes** (`get_minutes_of_meeting`)
- **Recomendaciones** (`get_next_steps_recommendations`)
- **Recomendaciones prioritarias y clasificación** (`get_priority_recommendations`)

No necesitas cambiar el código de `tasks.py` - la selección entre Ollama y vLLM es automática basada en la configuración.

## Comparación: Ollama vs vLLM

| Característica | Ollama | vLLM |
|---------------|--------|------|
| API | `/api/generate` (propietaria) | `/v1/chat/completions` (OpenAI-compatible) |
| Formato | `prompt` + `options` | `messages` (OpenAI format) |
| Rendimiento | Bueno | Excelente (optimizado para GPU) |
| Escalabilidad | Limitada | Alta (mejor manejo de concurrencia) |
| Configuración | `config.ollama_*` | `config.vllm_*` o `USE_VLLM=true` |

## Funciones Adaptadas

Se han creado versiones adaptadas de las funciones principales:

1. **`summary_vllm.py`**: `get_minutes_of_meeting_vllm()`
   - Usa formato OpenAI messages en lugar de prompt
   - Compatible con la misma interfaz que `summary.py`

2. **`recommendations_vllm.py`**: 
   - `get_next_steps_recommendations_vllm()`
   - `get_priority_recommendations_vllm()`
   - Mismo parsing de clasificación que la versión de Ollama

## Selección Automática

El sistema selecciona automáticamente qué usar:

```python
# En tasks.py
if config.use_vllm and VLLM_AVAILABLE:
    # Usar vLLM
    minutes_of_meeting = get_minutes_of_meeting_vllm(...)
else:
    # Usar Ollama (por defecto)
    minutes_of_meeting = get_minutes_of_meeting(...)
```

## Troubleshooting

### vLLM no se está usando

1. Verifica que `vllm.enabled = true` en `config.json` o `USE_VLLM=true` en variables de entorno
2. Verifica que los módulos `summary_vllm.py` y `recommendations_vllm.py` existan
3. Revisa los logs de Celery para ver qué está usando

### Error: "Model does not exist"

1. Verifica que el modelo esté disponible en vLLM: `curl http://localhost:8000/v1/models`
2. Ajusta `vllm.model` en `config.json` al nombre exacto del modelo disponible
3. El código intentará detectar automáticamente modelos disponibles

### Error de conexión

1. Verifica que vLLM esté corriendo: `curl http://localhost:8000/v1/models`
2. Si usas Nginx, verifica la configuración del reverse proxy
3. Verifica que el Bearer Token sea válido (si se requiere)

## Migración desde Ollama

Para migrar de Ollama a vLLM:

1. **Configurar vLLM** en `config.json` (ver arriba)
2. **Iniciar vLLM** con el modelo deseado
3. **Reiniciar workers de Celery** para que carguen la nueva configuración
4. **Verificar logs** para confirmar que está usando vLLM

No necesitas cambiar el código de procesamiento - todo es automático.

## Gestión de GPU

**IMPORTANTE**: Cuando usas vLLM, el modelo está cargado y gestionado por el servidor vLLM, no por nuestro código Python. Por lo tanto:

- ✅ **vLLM gestiona su propia GPU**: El servidor vLLM carga el modelo en GPU y gestiona toda la memoria y recursos
- ✅ **Monitoreo disponible**: Hemos agregado un módulo `vllm_gpu_monitor.py` que monitorea el estado de la GPU antes de hacer peticiones (solo informativo)
- ❌ **No podemos gestionar GPU directamente**: No podemos liberar memoria, cargar/descargar modelos, o controlar el uso de GPU desde nuestro código

### Monitoreo de GPU

El sistema automáticamente monitorea el estado de la GPU antes de hacer peticiones a vLLM. Esto incluye:
- Memoria total, usada y libre
- Utilización de GPU y memoria
- Temperatura
- Procesos usando la GPU

Para instalar el módulo de monitoreo:
```bash
pip install nvidia-ml-py3
```

Si no está instalado, el sistema continuará funcionando pero sin monitoreo de GPU.

### Gestión de GPU en vLLM

Para gestionar la GPU cuando usas vLLM, debes:
1. **Configurar vLLM al iniciarlo**: Usa parámetros como `--gpu-memory-utilization`, `--max-model-len`, etc.
2. **Monitorear vLLM directamente**: Usa `nvidia-smi` o las métricas de vLLM
3. **Ajustar configuración de vLLM**: Modifica los parámetros de inicio de vLLM según tus necesidades

Ejemplo de inicio de vLLM con gestión de memoria:
```bash
python -m vllm.entrypoints.openai.api_server \
    --model Llama-3.3-70B-Instruct-FP8 \
    --gpu-memory-utilization 0.9 \
    --max-model-len 8192 \
    --port 8000
```

## Notas

- vLLM y Ollama pueden coexistir - solo cambia cuál se usa según la configuración
- Los prompts son los mismos, solo cambia el formato de la petición
- vLLM es más eficiente para procesamiento en paralelo con múltiples workers
- Para desarrollo local, puedes seguir usando Ollama sin problemas
- **vLLM gestiona su propia GPU** - nuestro código solo hace peticiones HTTP al servidor vLLM

