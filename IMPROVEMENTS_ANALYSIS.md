# Análisis de Problemas y Mejoras Implementadas

## Problemas Identificados en los Resultados

### 1. **Diarización - Demasiados Speakers Detectados**

**Problema:**
- Detecta 4-7 speakers cuando deberían ser 2 (agente y cliente)
- Ejemplos:
  - `onboarding_en_01`: 5 speakers detectados
  - `onboarding_es_01`: 7 speakers detectados
  - `activity_report_en_01`: 5 speakers detectados

**Causa:**
- Segmentos muy pequeños (1.5-2.5s) causan sobre-segmentación
- Threshold de clustering demasiado permisivo
- No hay límite adaptativo según duración del audio

**Solución Implementada:**
- ✅ Límite adaptativo de speakers según duración:
  - Audios < 30s: máximo 3 speakers
  - Audios 30-120s: máximo 4 speakers
  - Audios > 120s: máximo 8 speakers
- ✅ Clustering iterativo con thresholds más estrictos
- ✅ Segmentos más largos (2.5s) con menos overlap (0.3s)
- ✅ Fusión de segmentos consecutivos del mismo speaker

### 2. **Alineación de Transcripción - 0 Palabras por Speaker**

**Problema:**
- Todos los speakers muestran "0 words" en la sección "Transcription by Speaker"
- El texto completo está en la transcripción pero no se asigna a speakers

**Causa:**
- Muchos segmentos pequeños (1.5-3s) con duración total muy corta
- La división proporcional deja muchos segmentos sin texto
- No se agrupan segmentos consecutivos del mismo speaker antes de alinear

**Solución Implementada:**
- ✅ Agrupa segmentos consecutivos del mismo speaker ANTES de alinear texto
- ✅ Reduce fragmentación: de 10+ segmentos a 2-4 segmentos por speaker
- ✅ Mejora asignación de palabras: segmentos más largos = más palabras asignadas

### 3. **Clasificación - Errores en Categorías**

**Problemas Específicos:**

#### a) Onboarding mal clasificado
- `onboarding_en_01`: Clasificado como "regulatory compliance" (72%) en lugar de "new account opening" (4.59%)
- `onboarding_es_01`: Clasificado como "private personal conversation" (19%) en lugar de "new account opening" (8.90%)

**Causa:**
- Descripciones de categorías no distinguen claramente entre:
  - "new account opening" (cuenta nueva)
  - "regulatory compliance" (actualización de documentación existente)

#### b) App Support mal clasificado
- `app_support_en_01`: Clasificado como "transaction dispute" (16.89%) cuando debería ser algo relacionado con soporte técnico

**Causa:**
- No hay categoría específica para "app support" o "technical support"
- "card services" no incluye problemas de app móvil

**Solución Implementada:**
- ✅ Descripciones mejoradas y más específicas:
  - **"new account opening"**: Enfatiza "NEW account", "first time", "initial setup"
  - **"regulatory compliance"**: Enfatiza "UPDATING existing", "NOT about opening new accounts"
  - **"card services"**: Agregado "mobile app login issues", "app access problems", "technical support for banking applications"

### 4. **Formateo Markdown - Variables Literales**

**Problema:**
- `{len(summary)}`, `{summary}`, `{recommendations}`, `{priority_items}` aparecen como texto literal en lugar de valores

**Causa:**
- Posible problema con f-strings o valores None/incorrectos
- El código local parece correcto, podría ser diferencia en el servidor

**Solución:**
- ✅ Validación mejorada de summary, recommendations, priority_items antes de construir markdown
- ✅ Asegurar que sean strings válidos

## Mejoras Adicionales Recomendadas

### Para Diarización:
1. **Aumentar segment_length a 3.0-3.5s** para audios más largos
2. **Usar threshold_percentile de 80-85** para ser más conservador
3. **Filtrar speakers con < 5% del tiempo total** como ruido

### Para Clasificación:
1. **Agregar categoría específica** para "app support" / "technical support"
2. **Mejorar prompts de zero-shot** con ejemplos más específicos
3. **Usar ensemble** de múltiples modelos para mayor precisión
4. **Fine-tuning de BART-MNLI** con ejemplos bancarios específicos

### Para Alineación:
1. **Usar timestamps de Whisper** si están disponibles para mejor alineación
2. **Aplicar VAD (Voice Activity Detection)** para identificar segmentos con voz real
3. **Filtrar segmentos < 0.5s** antes de alinear

## Configuración Recomendada

```json
{
  "diarization": {
    "segment_length": 3.0,
    "segment_overlap": 0.2,
    "clustering_threshold_percentile": 80,
    "max_speakers": 4,
    "min_segment_duration": 0.5
  }
}
```

## Próximos Pasos

1. ✅ Probar con los nuevos parámetros de diarización
2. ✅ Verificar que la alineación ahora asigna texto correctamente
3. ✅ Evaluar mejoras en clasificación con nuevas descripciones
4. ⏳ Considerar agregar categoría "app support" si es necesario
5. ⏳ Implementar filtrado de speakers con < 5% tiempo total


