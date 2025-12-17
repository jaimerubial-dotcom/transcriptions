# Diarización de Hablantes con pyannote.audio

## Descripción

Se ha integrado pyannote.audio para realizar diarización de hablantes (identificación de quién habla y cuándo) en las grabaciones de audio. Esta información se utiliza para mejorar la clasificación y sumarización.

## Características

- **Identificación de hablantes**: Detecta automáticamente cuántos hablantes hay en la grabación
- **Segmentación por turnos**: Identifica los segmentos de tiempo donde cada hablante está hablando
- **Alineación con transcripción**: Asocia el texto transcrito con cada hablante
- **Integración en workflow**: Se ejecuta entre la transcripción y la clasificación

## Configuración

### 1. Instalar pyannote.audio

```bash
pip install pyannote.audio
```

### 2. Obtener Token de HuggingFace

1. Visita https://huggingface.co/pyannote/speaker-diarization-3.1
2. Acepta los términos de uso del modelo
3. Ve a https://huggingface.co/settings/tokens
4. Crea un token de acceso (read access es suficiente)
5. Copia el token

### 3. Configurar en `config.json`

```json
{
  "pyannote": {
    "model_name": "pyannote/speaker-diarization-3.1",
    "huggingface_token": "tu_token_aqui",
    "enabled": true
  }
}
```

## Flujo de Procesamiento

1. **Transcripción** (Whisper) → Texto completo
2. **Diarización** (pyannote) → Segmentos por hablante
3. **Alineación** → Asociar texto con hablantes
4. **Clasificación** → Usa texto con etiquetas de hablantes
5. **Sumarización** → Usa texto segmentado por hablantes
6. **Guardado** → Incluye información de diarización

## Valor Añadido

### 1. Mejora en Clasificación
- El texto con etiquetas de hablantes (`SPEAKER_00: texto...`) proporciona mejor contexto
- El clasificador puede entender mejor quién está hablando
- Útil para identificar roles (cliente vs banquero)

### 2. Mejora en Sumarización
- El resumen puede identificar quién dijo qué
- Mejor comprensión de la interacción entre participantes
- Resúmenes más estructurados por hablante

### 3. Análisis de Interacciones
- Distribución de tiempo de habla por participante
- Identificación de turnos de conversación
- Análisis de dinámica de la conversación

## Estructura de Datos

### Resultado de Diarización

```python
{
    'segments': [
        {
            'start': 0.0,
            'end': 5.2,
            'speaker': 'SPEAKER_00',
            'duration': 5.2
        },
        ...
    ],
    'speakers': ['SPEAKER_00', 'SPEAKER_01'],
    'total_speakers': 2,
    'total_duration': 120.5,
    'speaking_time': {
        'SPEAKER_00': 60.3,
        'SPEAKER_01': 60.2
    }
}
```

### Transcripción Alineada

```python
{
    'full_text': 'Texto completo...',
    'segments': [
        {
            'start': 0.0,
            'end': 5.2,
            'speaker': 'SPEAKER_00',
            'text': 'Fragmento de texto...',
            'word_count': 25,
            'duration': 5.2
        },
        ...
    ],
    'by_speaker': {
        'SPEAKER_00': 'Todo el texto de este hablante...',
        'SPEAKER_01': 'Todo el texto de este hablante...'
    }
}
```

## Ejemplo de Uso en Resultados

El archivo Markdown guardado incluirá:

```markdown
## Speaker Diarization

- **Total Speakers**: 2
- **Total Duration**: 120.50 seconds (2.01 minutes)
- **Total Segments**: 15

**Speaking Time Distribution**:
- SPEAKER_00: 60.30s (50.0%)
- SPEAKER_01: 60.20s (50.0%)

## Transcription by Speaker

### SPEAKER_00 (150 words)

Texto del primer hablante...

### SPEAKER_01 (145 words)

Texto del segundo hablante...
```

## Requisitos

- **GPU**: Recomendado para mejor rendimiento (pyannote puede usar GPU)
- **Memoria**: ~2-4 GB adicionales de VRAM
- **Tiempo**: Añade ~10-30 segundos por audio (dependiendo de la duración)

## Troubleshooting

### Error: "Model requires authentication"
- Verifica que el token de HuggingFace esté configurado correctamente
- Asegúrate de haber aceptado los términos en la página del modelo

### Error: "CUDA out of memory"
- pyannote puede usar mucha memoria GPU
- Considera procesar audios más cortos o reducir batch size

### Diarización lenta
- Normal para audios largos (>10 minutos)
- Considera deshabilitar temporalmente si es necesario: `"enabled": false`

### Mala calidad de diarización
- pyannote funciona mejor con audio de calidad (16kHz+, mono)
- Audios con mucho ruido o múltiples hablantes simultáneos pueden ser problemáticos

## Deshabilitar Diarización

Si necesitas deshabilitar la diarización temporalmente:

```json
{
  "pyannote": {
    "enabled": false
  }
}
```

El sistema continuará funcionando normalmente, simplemente no incluirá información de diarización.




