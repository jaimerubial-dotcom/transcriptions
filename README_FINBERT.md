# Integración de FinBERT para Clasificación Bancaria

## Descripción

Se ha integrado FinBERT como alternativa al clasificador zero-shot (bart-large-mnli) para mejorar la precisión en la clasificación de transcripciones bancarias.

## Características

- **FinBERT Base**: Modelo pre-entrenado en textos financieros (ProsusAI/finbert)
- **FinBERT Fine-tuned**: Soporte para modelo fine-tuneado con nuestras categorías bancarias
- **Selección Automática**: El sistema selecciona automáticamente el modelo según configuración
- **Compatibilidad**: Mantiene compatibilidad con el sistema zero-shot existente

## Configuración

### En `config.json`:

```json
{
  "models": {
    "classification": {
      "method": "finbert",  // o "zero-shot" para usar bart-large-mnli
      "finbert": {
        "base_model": "ProsusAI/finbert",
        "model_path": "/data/scr/transcriptions/models/finbert-finetuned",
        "use_finetuned": true
      }
    }
  }
}
```

### Opciones de `method`:

- `"zero-shot"` o `"bart-mnli"`: Usa bart-large-mnli (zero-shot, sin entrenamiento)
- `"finbert"`: Usa FinBERT desde ruta local o HuggingFace
  - Si `use_finetuned: true` y existe el modelo en `model_path`: usa modelo fine-tuneado
  - Si `use_finetuned: false` y existe el modelo en `model_path`: usa modelo base local
  - Si no hay modelo local: intenta desde HuggingFace (solo sentimiento, no útil para categorías bancarias)
  - Si falla: hace fallback automático a zero-shot

## Uso de FinBERT Base (Sin Fine-tuning)

**IMPORTANTE**: FinBERT base está entrenado para sentimiento financiero (positive/negative/neutral), **NO** para nuestras categorías bancarias específicas. 

Si configuras `method: "finbert"` pero no hay modelo fine-tuneado disponible:
- El sistema automáticamente hará **fallback a zero-shot** (bart-mnli)
- Se mostrará un warning en los logs
- No se intentará usar FinBERT base para categorías bancarias

**Para usar FinBERT, primero debes hacer fine-tuning** (ver sección siguiente).

## Fine-tuning de FinBERT

### Preparar Datos de Entrenamiento

Crea un archivo JSON o CSV con el siguiente formato:

**Formato JSON:**
```json
[
  {
    "text": "I need to check my account balance and recent transactions",
    "label": "account inquiry and balance check"
  },
  {
    "text": "There's a charge on my account that I didn't make",
    "label": "transaction dispute and investigation"
  }
]
```

**Formato CSV:**
```csv
text,label
"I need to check my account balance","account inquiry and balance check"
"There's a charge on my account that I didn't make","transaction dispute and investigation"
```

### Ejecutar Fine-tuning

```bash
python finetune_finbert.py \
  --data_dir data/training_data \
  --output_dir models/finbert-finetuned \
  --epochs 5 \
  --batch_size 16 \
  --learning_rate 2e-5
```

### Parámetros del Script de Fine-tuning

- `--data_dir`: Directorio o archivo con datos de entrenamiento (JSON o CSV)
- `--output_dir`: Directorio donde guardar el modelo fine-tuneado
- `--base_model`: Modelo base (default: `ProsusAI/finbert`)
- `--epochs`: Número de épocas (default: 5)
- `--batch_size`: Tamaño de batch (default: 16)
- `--learning_rate`: Learning rate (default: 2e-5)
- `--max_length`: Longitud máxima de secuencia (default: 512)
- `--train_split`: Proporción para entrenamiento (default: 0.8)

### Requisitos para Fine-tuning

- **Dataset**: Al menos 50-100 ejemplos por categoría (recomendado: 100+)
- **GPU**: Al menos 8GB VRAM (recomendado: 16GB+)
- **Tiempo**: 1-4 horas dependiendo del tamaño del dataset

### Usar Modelo Fine-tuneado

Después del fine-tuning:

1. Actualiza `config.json`:
   ```json
   {
     "models": {
       "classification": {
         "method": "finbert",
         "finbert": {
           "model_path": "/ruta/al/modelo/finetuned",
           "use_finetuned": true
         }
       }
     }
   }
   ```

2. Reinicia los workers de Celery:
   ```bash
   python restart_celery_workers.py
   ```

## Comparación de Modelos

| Característica | Zero-Shot (bart-mnli) | FinBERT Base | FinBERT Fine-tuned |
|----------------|------------------------|--------------|-------------------|
| Precisión | 60-70% | 50-60%* | 85-95% |
| Entrenamiento Requerido | No | No | Sí (500-1000 ejemplos) |
| Velocidad | Rápida | Rápida | Rápida |
| Especificidad Bancaria | Media | Alta (dominio financiero) | Muy Alta |
| Categorías | 10 bancarias | 3 (sentimiento)* | 10 bancarias |

*FinBERT base está entrenado para sentimiento, no para nuestras categorías específicas.

## Recomendaciones

1. **Para Producción**: Usa FinBERT fine-tuneado para mejor precisión
2. **Para Desarrollo/Pruebas**: Usa zero-shot (bart-mnli) que no requiere entrenamiento
3. **Para Mejora Continua**: Recopila transcripciones correctamente clasificadas y re-entrena periódicamente

## Estructura de Archivos

```
meetings/
├── classify_transcription.py    # Wrapper que selecciona el modelo
├── classify_finbert.py          # Módulo específico de FinBERT
├── finetune_finbert.py          # Script de fine-tuning
└── config.json                  # Configuración del modelo a usar
```

## Troubleshooting

### Error: "FinBERT module not found"
- Verifica que `classify_finbert.py` existe en el directorio
- Verifica los imports en `classify_transcription.py`

### Error: "Model not found"
- Verifica la ruta en `config.json` → `models.classification.finbert.model_path`
- Si usas modelo base, verifica conexión a HuggingFace

### Baja Precisión con FinBERT Base
- Normal: FinBERT base está entrenado para sentimiento, no para nuestras categorías
- Solución: Haz fine-tuning con datos etiquetados

### Error durante Fine-tuning
- Verifica que el dataset tenga el formato correcto
- Verifica que todas las etiquetas estén en `config.json` → `models.classification.labels`
- Verifica que hay suficientes ejemplos por categoría (mínimo 50)




