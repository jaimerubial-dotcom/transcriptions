# Procesador de Audios Mock

Este script permite procesar todos los archivos de audio de la carpeta `mock_data/audios` en paralelo usando RabbitMQ/Celery, sin necesidad de subirlos manualmente por la interfaz web.

## Características

- ✅ Lee automáticamente todos los archivos de audio de `mock_data/audios`
- ✅ Procesa los archivos en **paralelo** usando RabbitMQ/Celery
- ✅ No modifica el código de procesamiento existente
- ✅ Reutiliza la misma tarea `process_audio` que usa la interfaz web
- ✅ Opciones para copiar archivos o usar directamente desde mock_data

## Requisitos Previos

1. **RabbitMQ debe estar corriendo** en `gvaiadev1:5672`
2. **Redis debe estar corriendo** en `127.0.0.1:6379`
3. **Celery worker debe estar corriendo** para procesar las tareas

Para iniciar el Celery worker:

### Opción 1: Un solo worker (GPU única)
```bash
celery -A tasks worker --loglevel=info
```

### Opción 2: Múltiples workers (una GPU por worker) - RECOMENDADO para H100
```bash
# Usar el script automático (detecta GPUs automáticamente)
python start_celery_workers_multi_gpu.py --detach

# O manualmente en terminales separadas:
# Terminal 1: CUDA_VISIBLE_DEVICES=0 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu0@%h
# Terminal 2: CUDA_VISIBLE_DEVICES=1 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu1@%h
# Terminal 3: CUDA_VISIBLE_DEVICES=2 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu2@%h
# Terminal 4: CUDA_VISIBLE_DEVICES=3 celery -A tasks worker --loglevel info --concurrency 1 --hostname=worker-gpu3@%h
```

**Ver documentación completa en `README_MULTI_GPU_CELERY.md`**

## Uso Básico

### Procesar todos los archivos

```bash
python process_mock_audios.py
```

Esto:
1. Lee todos los archivos de audio de `mock_data/audios`
2. Convierte cada archivo a WAV
3. Envía cada archivo a la cola de Celery para procesamiento en paralelo

### Opciones Disponibles

#### Modo Dry-Run (solo mostrar qué haría)

```bash
python process_mock_audios.py --dry-run
```

Muestra qué archivos se procesarían sin enviarlos realmente a la cola.

#### Copiar archivos antes de procesar

```bash
python process_mock_audios.py --copy
```

Copia los archivos a `data/uploaded_recordings` antes de procesarlos. Útil si quieres mantener una copia de los archivos procesados.

#### Limitar número de archivos

```bash
python process_mock_audios.py --limit 5
```

Procesa solo los primeros 5 archivos. Útil para pruebas.

#### Combinar opciones

```bash
python process_mock_audios.py --copy --limit 3
```

## Flujo de Procesamiento

1. **Lectura de archivos**: El script lee todos los archivos `.mp4`, `.wav`, `.mp3`, etc. de `mock_data/audios`

2. **Conversión a WAV**: Cada archivo se convierte a WAV usando `ffmpeg` (igual que en la interfaz web)

3. **Envío a cola**: Cada archivo se envía como una tarea independiente a Celery usando `process_audio.delay()`

4. **Procesamiento paralelo**: Celery distribuye las tareas entre los workers disponibles, procesándolas en paralelo

5. **Resultados**: Los resultados se pueden verificar usando:
   - La interfaz web: `http://gvaiadev1.corp.sch.ch:8085/check_task/<task_id>`
   - Comandos de Celery: `celery -A tasks inspect active`

## Ejemplo de Salida

```
============================================================
PROCESADOR DE AUDIOS MOCK
============================================================

Directorio de audios mock: /path/to/mock_data/audios
Modo: PROCESAMIENTO REAL
Copiar archivos: No (usar directamente)

Se encontraron 21 archivo(s) de audio:
  1. activity_report_en_01_Banker_Activity_Investment_Consultation.mp4
  2. activity_report_en_02_Banker_Activity_Mortgage_Consultation.mp4
  ...

[1/21] Procesando: activity_report_en_01_Banker_Activity_Investment_Consultation.mp4
  Convirtiendo activity_report_en_01_Banker_Activity_Investment_Consultation.mp4 a WAV...
  Enviando activity_report_en_01_Banker_Activity_Investment_Consultation.mp4 a cola de procesamiento...
  [OK] Tarea enviada - Task ID: abc123-def456-...

[2/21] Procesando: activity_report_en_02_Banker_Activity_Mortgage_Consultation.mp4
  ...

============================================================
RESUMEN
============================================================
Total de archivos encontrados: 21
Archivos procesados: 21
Tareas enviadas: 21

Task IDs enviados:
  - abc123-def456-...
  - xyz789-uvw012-...
  ...

Para verificar el estado de las tareas:
  - Visita: http://gvaiadev1.corp.sch.ch:8085/check_task/<task_id>
  - O usa: celery -A tasks inspect active

NOTA: Los archivos se procesarán en paralelo usando RabbitMQ/Celery
      Puedes verificar el progreso en los logs de Celery o en la interfaz web
```

## Ventajas sobre Procesamiento Secuencial

- **Velocidad**: Múltiples archivos se procesan simultáneamente
- **Eficiencia**: Aprovecha todos los workers disponibles
- **Escalabilidad**: Puedes agregar más workers para procesar más rápido
- **No bloquea**: El script termina rápidamente después de enviar las tareas

## Notas Importantes

1. **El script no espera a que terminen las tareas**: Solo las envía a la cola y termina. Para verificar el progreso, usa los métodos mencionados arriba.

2. **Los archivos se procesan igual que en la interfaz web**: Usan la misma función `process_audio` que incluye:
   - Transcripción de audio
   - Generación de resumen
   - Generación de recomendaciones

3. **Los resultados están disponibles en la misma interfaz web**: Puedes ver los resultados usando el task_id en la URL `/results/<task_id>`

## Troubleshooting

### Error: "No module named 'tasks'"
Asegúrate de ejecutar el script desde el directorio raíz del proyecto.

### Error: "Connection refused" (RabbitMQ)
Verifica que RabbitMQ esté corriendo y accesible en `gvaiadev1:5672`.

### Las tareas no se procesan
Verifica que el Celery worker esté corriendo:
```bash
celery -A tasks worker --loglevel=info
```

### Ver tareas en cola
```bash
celery -A tasks inspect active
celery -A tasks inspect scheduled
celery -A tasks inspect reserved
```





