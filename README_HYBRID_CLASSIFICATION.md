# Estrategia Híbrida de Clasificación: Zero-Shot + FinBERT Sentiment

## Descripción

Se ha implementado una estrategia híbrida que combina:
- **Zero-Shot (bart-mnli)**: Para clasificación en categorías bancarias específicas
- **FinBERT Base**: Para análisis de sentimiento (positive/negative/neutral)

Esta combinación proporciona valor adicional al sistema de clasificación.

## Valor Añadido de la Estrategia Híbrida

### 1. **Priorización de Casos**
- **Sentimiento negativo**: Indica urgencia, frustración del cliente, problemas serios
- **Sentimiento positivo**: Conversaciones normales, clientes satisfechos
- **Sentimiento neutral**: Información factual, procesos rutinarios

### 2. **Contexto Emocional**
- Ayuda a entender el tono de la conversación
- Identifica situaciones que requieren atención inmediata
- Mejora la comprensión del estado emocional del cliente

### 3. **Enriquecimiento de Metadatos**
- Cada transcripción ahora tiene:
  - **Categoría bancaria** (de zero-shot): "account inquiry", "fraud alert", etc.
  - **Sentimiento** (de FinBERT): "positive", "negative", "neutral"
  - **Score de confianza** para ambos

## Configuración

### En `config.json`:

```json
{
  "models": {
    "classification": {
      "method": "hybrid",
      "finbert": {
        "model_path": "/data/scr/transcriptions/models/finbert",
        "use_finetuned": false
      }
    }
  }
}
```

### Opciones de `method`:

- `"zero-shot"`: Solo categorías bancarias (bart-mnli)
- `"finbert"`: Solo FinBERT (sentimiento si es base, categorías si es fine-tuneado)
- `"hybrid"`: **Categorías bancarias (zero-shot) + Sentimiento (FinBERT)** ⭐ Recomendado

## Ejemplo de Resultado Híbrido

```json
{
  "label": "fraud alert and security incident",
  "score": 0.85,
  "confidence": "high",
  "model_type": "hybrid_zero-shot_finbert",
  "sentiment": {
    "label": "negative",
    "score": 0.72,
    "all_scores": {
      "positive": 0.15,
      "negative": 0.72,
      "neutral": 0.13
    }
  }
}
```

## Casos de Uso

### Caso 1: Priorización Automática
- **Categoría**: "fraud alert" + **Sentimiento**: "negative" = **ALTA PRIORIDAD**
- **Categoría**: "account inquiry" + **Sentimiento**: "positive" = Prioridad normal

### Caso 2: Detección de Problemas
- **Categoría**: "transaction dispute" + **Sentimiento**: "negative" = Cliente frustrado, necesita atención urgente
- **Categoría**: "transaction dispute" + **Sentimiento**: "neutral" = Consulta informativa

### Caso 3: Análisis de Satisfacción
- **Categoría**: "new account opening" + **Sentimiento**: "positive" = Cliente satisfecho con el proceso
- **Categoría**: "new account opening" + **Sentimiento**: "negative" = Problemas en el proceso de onboarding

## Ventajas de la Estrategia Híbrida

1. **Mejor Priorización**: Los casos negativos se pueden priorizar automáticamente
2. **Contexto Completo**: Tienes tanto la categoría como el sentimiento
3. **Sin Fine-tuning**: No necesitas entrenar FinBERT, solo usarlo para sentimiento
4. **Robustez**: Si FinBERT falla, zero-shot sigue funcionando
5. **Valor Inmediato**: Aprovecha FinBERT sin necesidad de fine-tuning

## Comparación de Métodos

| Método | Categorías Bancarias | Sentimiento | Priorización | Complejidad |
|--------|---------------------|-------------|--------------|-------------|
| Zero-shot | ✅ Sí | ❌ No | ❌ No | Baja |
| FinBERT Base | ❌ No | ✅ Sí | ✅ Sí | Media |
| FinBERT Fine-tuned | ✅ Sí | ❌ No* | ❌ No* | Alta (requiere entrenamiento) |
| **Híbrido** | ✅ Sí | ✅ Sí | ✅ Sí | Media |

*FinBERT fine-tuneado está entrenado para categorías, no para sentimiento

## Recomendación

**Usa `method: "hybrid"`** para obtener:
- Clasificación precisa en categorías bancarias (zero-shot)
- Análisis de sentimiento para priorización (FinBERT)
- Mejor comprensión del contexto emocional de cada llamada

## Implementación Técnica

1. **FinBERT** analiza el sentimiento primero
2. **Zero-shot** clasifica en categorías bancarias
3. Los resultados se combinan en un solo objeto
4. El sentimiento se incluye como metadata adicional

## Ejemplo de Uso en Código

```python
result = classify_transcription(transcription_text)

# Categoría bancaria
category = result['label']  # "fraud alert and security incident"
category_score = result['score']  # 0.85

# Sentimiento (si está disponible)
if 'sentiment' in result:
    sentiment = result['sentiment']['label']  # "negative"
    sentiment_score = result['sentiment']['score']  # 0.72
    
    # Priorizar si es negativo y categoría crítica
    if sentiment == 'negative' and category in ['fraud alert', 'transaction dispute']:
        priority = 'HIGH'
```




