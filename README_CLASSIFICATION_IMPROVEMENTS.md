# Mejoras en Clasificación Zero-Shot para Sector Bancario

## Problema Identificado

El clasificador actual está clasificando la mayoría de las transcripciones como "support" con scores bajos (0.38-0.52), lo que indica que las etiquetas son demasiado genéricas y no capturan la especificidad del sector bancario.

## Solución Implementada

### 1. Etiquetas Más Específicas del Sector Bancario

Se han reemplazado las 6 etiquetas genéricas por **10 etiquetas específicas** del sector bancario:

#### Nuevas Categorías:

1. **account inquiry and balance check**
   - Consultas de saldo, historial de transacciones, estados de cuenta, depósitos/retiros recientes

2. **transaction dispute and investigation**
   - Transacciones faltantes, cargos no autorizados, errores de transacción, pagos no recibidos

3. **fraud alert and security incident**
   - Actividad sospechosa, detección de fraude, brechas de seguridad, robo de identidad

4. **wire transfer and payment processing**
   - Transferencias internacionales/domésticas, pagos de facturas, procesamiento de pagos, SWIFT

5. **new account opening and KYC documentation**
   - Apertura de cuentas nuevas, formularios KYC, documentos de identificación, registro inicial

6. **loan application and credit services**
   - Solicitud de préstamos, hipotecas, líneas de crédito, tasas de interés, evaluación crediticia

7. **investment advisory and portfolio management**
   - Asesoría de inversiones, revisión de portafolio, fondos mutuos, acciones, bonos, planificación de retiro

8. **card services and ATM issues**
   - Problemas con tarjetas de débito/crédito, reemplazo de tarjetas, activación, reset de PIN

9. **regulatory compliance and documentation**
   - Actualizaciones de documentación KYC, requisitos regulatorios, formularios de cumplimiento, documentación anual

10. **private personal conversation**
    - Conversaciones personales no relacionadas con servicios bancarios

### 2. Descripciones Mejoradas

Cada etiqueta ahora tiene una descripción detallada que incluye:
- Ejemplos específicos de situaciones bancarias
- Términos técnicos del sector bancario
- Contexto claro para ayudar al modelo zero-shot

### 3. Umbrales de Confianza Ajustados

- **High**: 0.65 (antes 0.7) - Más realista para clasificación zero-shot
- **Medium**: 0.45 (antes 0.5) - Mejor distribución

## Ventajas de las Nuevas Etiquetas

1. **Más Específicas**: Capturan mejor las diferentes áreas del banco
2. **Menos Genéricas**: Evitan que todo caiga en "support"
3. **Mejor Distribución**: Permiten clasificar mejor las diferentes áreas de atención
4. **Contexto Bancario**: Incluyen terminología específica del sector

## Recomendaciones para Mejorar Aún Más

### Opción 1: Fine-tuning del Modelo (Recomendado para Producción)

**Ventajas:**
- Mayor precisión (85-95% vs 60-70% con zero-shot)
- Mejor comprensión del contexto bancario específico
- Reducción de falsos positivos

**Implementación:**

```python
# Ejemplo de estructura para fine-tuning (no implementado, solo referencia)
from transformers import Trainer, TrainingArguments

# 1. Preparar dataset etiquetado
# Formato: {"text": "transcripción...", "labels": "account inquiry and balance check"}

# 2. Fine-tuning con bart-large-mnli
training_args = TrainingArguments(
    output_dir="./results",
    num_train_epochs=3,
    per_device_train_batch_size=16,
    learning_rate=2e-5,
)

trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=train_dataset,
)

trainer.train()
```

**Requisitos:**
- Dataset de al menos 50-100 ejemplos por categoría (500-1000 total)
- Validación manual de transcripciones existentes
- Tiempo de entrenamiento: 2-4 horas en H100

### Opción 2: Usar Modelo Especializado en Finanzas

**Modelos alternativos:**
- `finbert` (modelo BERT fine-tuned en datos financieros)
- `roberta-base` fine-tuned en datos bancarios
- Modelos específicos de clasificación de texto financiero

**Ventajas:**
- Ya entrenados en dominio financiero
- Pueden requerir menos fine-tuning

### Opción 3: Clasificación en Dos Etapas

1. **Primera etapa**: Clasificar en categorías generales (bancario vs privado)
2. **Segunda etapa**: Si es bancario, clasificar en subcategorías específicas

**Ventajas:**
- Mejor separación entre conversaciones privadas y bancarias
- Puede mejorar precisión en cada etapa

### Opción 4: Ajuste de Descripciones Basado en Resultados

Monitorear clasificaciones y ajustar descripciones basándose en:
- Transcripciones mal clasificadas
- Scores bajos consistentes
- Feedback de usuarios

## Implementación Actual

La implementación actual usa:
- **Modelo**: bart-large-mnli (zero-shot, sin fine-tuning)
- **Etiquetas**: 10 categorías específicas del sector bancario
- **Descripciones**: Detalladas con ejemplos y terminología bancaria
- **Umbrales**: Ajustados para mejor distribución

## Próximos Pasos Recomendados

1. **Monitorear resultados** con las nuevas etiquetas
2. **Recopilar datos** de transcripciones correctamente clasificadas
3. **Considerar fine-tuning** si la precisión no mejora suficiente
4. **Ajustar descripciones** basándose en resultados reales

## Métricas a Monitorear

- Distribución de clasificaciones (no debería estar concentrado en una categoría)
- Scores promedio por categoría
- Tasa de confianza "high" vs "low"
- Casos de clasificación incorrecta




