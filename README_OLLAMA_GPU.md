# Configuración de Ollama para usar GPU

## Problema
Ollama no está usando GPU cuando se ejecutan las tareas de summary, recommendations, etc. Esto es normal porque Ollama por defecto usa CPU a menos que se configure explícitamente.

## Solución

### Opción 1: Configurar el servidor Ollama para usar GPU (Recomendado)

El servidor Ollama debe estar iniciado con soporte GPU. Si Ollama está corriendo como servicio, verifica que:

1. **Verificar que Ollama detecta las GPUs:**
   ```bash
   ollama list
   ollama show <model_name> --modelfile
   ```

2. **Iniciar Ollama con GPU explícitamente:**
   ```bash
   # Si Ollama está corriendo como servicio, detenerlo primero
   sudo systemctl stop ollama
   
   # Iniciar Ollama con GPU (ajusta según tu configuración)
   CUDA_VISIBLE_DEVICES=0,1,2,3 ollama serve
   ```

3. **O configurar en el servicio systemd:**
   Edita `/etc/systemd/system/ollama.service` y agrega:
   ```ini
   [Service]
   Environment="CUDA_VISIBLE_DEVICES=0,1,2,3"
   ```

### Opción 2: Verificar que el modelo soporta GPU

Algunos modelos GGUF pueden estar configurados para CPU. Verifica el modelo:

```bash
ollama show <model_name>
```

Si el modelo está configurado para CPU, puedes forzar GPU editando el Modelfile o usando un modelo diferente.

### Opción 3: Usar variables de entorno en el código

Si el servidor Ollama está en la misma máquina, puedes asegurar que use GPU configurando variables de entorno antes de iniciar los workers de Celery:

```bash
export CUDA_VISIBLE_DEVICES=0,1,2,3
python start_celery_workers_multi_gpu.py
```

## Verificación

Para verificar que Ollama está usando GPU:

1. **Monitorear uso de GPU durante una petición:**
   ```bash
   watch -n 1 nvidia-smi
   ```

2. **Verificar logs de Ollama:**
   Los logs del servidor Ollama deberían mostrar información sobre el uso de GPU.

3. **Verificar en los logs de Celery:**
   Los logs deberían mostrar tiempos de respuesta más rápidos cuando se usa GPU.

## Nota Importante

Las opciones en `config.json` bajo `ollama.options` solo afectan el comportamiento de generación (como `num_predict`, `temperature`, etc.), **NO** la selección de dispositivo (CPU vs GPU). La selección de dispositivo se hace a nivel del servidor Ollama.




