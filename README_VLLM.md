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

## Notas

- vLLM y Ollama pueden coexistir - solo cambia cuál se usa según la configuración
- Los prompts son los mismos, solo cambia el formato de la petición
- vLLM es más eficiente para procesamiento en paralelo con múltiples workers
- Para desarrollo local, puedes seguir usando Ollama sin problemas

