# Configuración de Celery con Múltiples GPUs

Este documento explica cómo configurar Celery para usar múltiples GPUs (especialmente H100 con 94GB cada una).

## Opción 1: Script Automático (Recomendado)

### Usar el script Python:

```bash
# Iniciar un worker por GPU (detecta automáticamente)
python start_celery_workers_multi_gpu.py --detach

# Especificar número de workers
python start_celery_workers_multi_gpu.py --workers 4 --detach

# Especificar GPUs a usar
python start_celery_workers_multi_gpu.py --gpus "0,1,2,3" --detach

# Con opciones personalizadas
python start_celery_workers_multi_gpu.py --concurrency 1 --loglevel info --detach
```

### Usar el script Bash (Linux):

```bash
# Hacer ejecutable
chmod +x start_celery_workers_multi_gpu.sh

# Iniciar workers en background
./start_celery_workers_multi_gpu.sh --detach

# Con opciones
./start_celery_workers_multi_gpu.sh --workers 4 --concurrency 1 --loglevel info --detach
```

## Opción 2: Manual (Terminales Separadas)

Para tener control total, inicia cada worker en una terminal separada:

### Terminal 1 - GPU 0:
```bash
CUDA_VISIBLE_DEVICES=0 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu0@%h
```

### Terminal 2 - GPU 1:
```bash
CUDA_VISIBLE_DEVICES=1 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu1@%h
```

### Terminal 3 - GPU 2:
```bash
CUDA_VISIBLE_DEVICES=2 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu2@%h
```

### Terminal 4 - GPU 3:
```bash
CUDA_VISIBLE_DEVICES=3 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu3@%h
```

## Verificar Workers Activos

```bash
# Listar workers activos
celery -A tasks inspect active

# Ver estadísticas
celery -A tasks inspect stats

# Ver workers registrados
celery -A tasks inspect registered
```

## Detener Workers

```bash
# Usar el script
python stop_celery_workers.py

# O comando directo
celery -A tasks control shutdown
```

## Configuración Recomendada para H100 (94GB)

Con 4 GPUs H100, la configuración recomendada es:

1. **4 workers**, uno por GPU
2. **Concurrency: 1** por worker (cada audio usa mucha memoria)
3. **Batch size automático**: El código detecta H100 y ajusta automáticamente el batch_size

### Ventajas de esta configuración:

- ✅ Cada worker tiene acceso exclusivo a una GPU completa (94GB)
- ✅ No hay competencia por memoria entre workers
- ✅ Procesamiento paralelo de hasta 4 audios simultáneos
- ✅ Gestión automática de memoria CUDA
- ✅ Mejor rendimiento que distribuir un modelo entre múltiples GPUs

## Gestión de Memoria

El código en `speech.py` incluye:

- ✅ Verificación de memoria antes de cargar el modelo
- ✅ Espera automática si no hay suficiente memoria
- ✅ Cálculo dinámico de batch_size según memoria disponible
- ✅ Detección automática de H100 (94GB) y ajuste de parámetros
- ✅ Limpieza exhaustiva de memoria después de procesar

## Monitoreo

Los logs mostrarán información de memoria:

```
[INFO] CUDA Memory Status:
       Total: 94.00 GB
       Used: 4.50 GB (4.8%)
       Free: 89.50 GB
       Required: 6.00 GB (model + processing + safety margin)
[INFO] Memory-based batch_size calculation:
       GPU Type: H100
       Available memory: 89.50 GB
       Usable memory: 87.50 GB
       Max batch by memory: 175
       Using batch_size=64 (GPUs: 4)
```

## Troubleshooting

### Workers no se inician:
- Verifica que RabbitMQ esté corriendo
- Verifica que Redis esté corriendo
- Revisa los logs en `logs/celery_worker_gpu*.log`

### Error de memoria CUDA:
- El código esperará automáticamente por memoria
- Si persiste, reduce el número de workers concurrentes
- Verifica que otros procesos no estén usando las GPUs

### Workers usan la misma GPU:
- Asegúrate de usar `CUDA_VISIBLE_DEVICES` correctamente
- Verifica con `nvidia-smi` qué GPU está usando cada worker




