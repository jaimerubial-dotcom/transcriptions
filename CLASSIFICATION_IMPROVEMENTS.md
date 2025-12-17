# Mejoras en Clasificación y Análisis de Sentimiento

## Problemas Identificados

### 1. Clasificación: Conversaciones Bancarias como "Private Personal Conversation"

**Problema:**
- Conversaciones bancarias legítimas se clasifican como "private personal conversation"
- Ejemplos:
  - `onboarding_es_01`: Clasificado como "private personal conversation" (19%) en lugar de "new account opening" (8.90%)
  - `app_support_en_01`: Clasificado como "transaction dispute" (16.89%) con baja confianza

**Causa:**
- BART-MNLI zero-shot no es específico para dominio bancario
- No hay filtrado basado en palabras clave bancarias
- Las hipótesis de zero-shot no son suficientemente específicas

### 2. FinBERT: Siempre Neutral

**Problema:**
- FinBERT siempre clasifica como "neutral" con scores altos (79-95%)
- No detecta sentimiento positivo o negativo en conversaciones bancarias

**Causa:**
- FinBERT fue entrenado en documentos financieros largos (reportes, noticias)
- Las transcripciones son muy cortas (50-200 palabras)
- El modelo necesita umbrales ajustados para textos cortos

## Mejoras Implementadas

### 1. Clasificación Mejorada (`classify_transcription.py`)

#### a) Hypothesis Template Mejorado
```python
# ANTES:
result = pipeline_obj(text, candidate_labels=labels)

# AHORA:
result = pipeline_obj(
    text,
    candidate_labels=labels,
    hypothesis_template="This banking conversation is about: {}"
)
```
**Efecto:** BART-MNLI entiende mejor el contexto bancario

#### b) Filtrado de "Private Personal Conversation"
- Detecta palabras clave bancarias (account, transfer, loan, cuenta, transferencia, etc.)
- Si hay ≥2 palabras clave bancarias pero fue clasificado como "private personal conversation":
  - Excluye "private personal conversation" de los scores
  - Reclasifica usando la mejor categoría bancaria restante
  - Registra el filtrado en los logs

**Código:**
```python
banking_keywords = ['account', 'balance', 'transfer', 'payment', ...]
banking_keyword_count = sum(1 for keyword in keywords if keyword in text_lower)
if banking_keyword_count >= 2 and label == 'private personal conversation':
    # Reclasificar excluyendo "private personal conversation"
```

### 2. FinBERT Mejorado para Textos Cortos (`classify_finbert.py`)

#### Ajuste de Sentimiento para Textos Cortos
- Si el texto tiene < 50 palabras Y neutral tiene score < 0.90:
  - Compara scores de positive vs negative
  - Si la diferencia es > 15%, usa el sentimiento más claro
  - Ajusta el label y score automáticamente

**Código:**
```python
if text_length < 50 and sentiment_label == 'neutral' and sentiment_score < 0.90:
    if abs(positive_score - negative_score) > 0.15:
        # Usar sentimiento más claro
```

## Modelos Alternativos Recomendados

### Para Clasificación de Categorías:

#### Opción 1: **FinTral** (Recomendado)
- Modelo específico para análisis financiero
- Basado en Mistral-7b
- Mejor rendimiento que GPT-4 en tareas financieras
- **Instalación:** Requiere descarga desde HuggingFace
- **Ventaja:** Especializado en dominio financiero

#### Opción 2: **Fine-tuning de BART-MNLI**
- Fine-tune BART-MNLI con ejemplos bancarios específicos
- Mejora significativa en precisión
- **Requisito:** Dataset de ejemplos etiquetados (100-500 por categoría)

#### Opción 3: **Ensemble de Modelos**
- Combinar BART-MNLI + FinBERT fine-tuneado + embeddings semánticos
- Mayor precisión pero más lento

### Para Análisis de Sentimiento:

#### Opción 1: **financial-sentiment-v1.1-base**
- Entrenado en textos financieros cortos (tweets, noticias breves)
- Mejor para conversaciones cortas que FinBERT base
- **Modelo:** `NOSIBLE/financial-sentiment-v1.1-base`
- **Instalación:** `pip install transformers` y cargar desde HuggingFace

#### Opción 2: **Fine-tuning de FinBERT con Conversaciones Cortas**
- Fine-tune FinBERT con dataset de conversaciones bancarias cortas
- Mejora significativa en detección de sentimiento
- **Requisito:** Dataset de conversaciones etiquetadas por sentimiento

#### Opción 3: **RoBERTa-base + Fine-tuning**
- Modelo más moderno que BERT
- Mejor para textos cortos
- Requiere fine-tuning con datos bancarios

## Implementación de Modelos Alternativos

### Para usar financial-sentiment-v1.1-base:

```python
from transformers import pipeline

sentiment_pipeline = pipeline(
    "sentiment-analysis",
    model="NOSIBLE/financial-sentiment-v1.1-base",
    device=0 if torch.cuda.is_available() else -1
)

result = sentiment_pipeline(text)
```

### Para usar FinTral (requiere más recursos):

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

model = AutoModelForCausalLM.from_pretrained("FinTral")
# Usar con prompts específicos para clasificación
```

## Configuración Recomendada

### Configuración Actual (Mejorada):
```json
{
  "models": {
    "classification": {
      "method": "hybrid",
      "model_path": "/path/to/bart-large-mnli",
      "confidence_thresholds": {
        "high": 0.65,
        "medium": 0.45
      }
    },
    "finbert": {
      "use_finetuned": false,
      "adjust_short_texts": true
    }
  }
}
```

### Configuración Futura (Con Modelos Mejorados):
```json
{
  "models": {
    "classification": {
      "method": "fintral",  // o "ensemble"
      "model_path": "/path/to/fintral",
      "use_keyword_filtering": true,
      "min_banking_keywords": 2
    },
    "sentiment": {
      "model": "financial-sentiment-v1.1-base",
      "adjust_short_texts": true,
      "sentiment_threshold": 0.15
    }
  }
}
```

## Próximos Pasos

1. ✅ **Implementado:** Filtrado de "private personal conversation"
2. ✅ **Implementado:** Hypothesis template mejorado
3. ✅ **Implementado:** Ajuste de FinBERT para textos cortos
4. ⏳ **Pendiente:** Probar con financial-sentiment-v1.1-base
5. ⏳ **Pendiente:** Considerar fine-tuning de BART-MNLI con ejemplos bancarios
6. ⏳ **Pendiente:** Evaluar FinTral si hay recursos disponibles

## Testing

Para probar las mejoras:

```python
from classify_transcription import classify_transcription

# Test con conversación bancaria
text = "Welcome to our bank. Today we will help you open a savings account."
result = classify_transcription(text)
print(result)
# Debería clasificar como "new account opening" y NO como "private personal conversation"
```

## Notas

- Las mejoras son **backward compatible** - no rompen código existente
- El filtrado de "private personal conversation" es automático y transparente
- FinBERT mejorado solo ajusta cuando detecta textos cortos con sentimiento ambiguo
- Los logs muestran cuando se aplican las mejoras para debugging


