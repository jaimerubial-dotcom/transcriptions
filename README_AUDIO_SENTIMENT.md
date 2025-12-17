# Análisis de Sentimiento desde Audio

## ¿Cómo Funciona?

El análisis de sentimiento desde audio extrae **características prosódicas** (tono, velocidad, energía) que no están presentes en el texto transcrito, pero que son cruciales para entender las emociones.

## Proceso Completo

### Paso 1: Extracción de Características Prosódicas

El sistema analiza el audio y extrae las siguientes características:

#### 1. **Energy (Energía RMS)**
- **Qué es**: Intensidad promedio del audio
- **Cómo se calcula**: `√(promedio(audio²))`
- **Qué indica**:
  - Alta energía → Emoción intensa (positiva o negativa)
  - Baja energía → Emoción suave o tristeza

#### 2. **Pitch (F0 - Frecuencia Fundamental)**
- **Qué es**: Tono de la voz (qué tan aguda o grave)
- **Cómo se calcula**: Usando FFT para encontrar la frecuencia dominante en el rango 80-400 Hz (voz humana)
- **Qué indica**:
  - Alto pitch (agudo) → Excitación, alegría, ansiedad
  - Bajo pitch (grave) → Tristeza, calma, seriedad

#### 3. **Tempo (Velocidad del Habla)**
- **Qué es**: Palabras por segundo aproximadas
- **Cómo se calcula**:
  1. Divide el audio en frames de 25ms
  2. Calcula la energía de cada frame
  3. Detecta pausas (frames con energía baja)
  4. Estima velocidad basándose en la proporción de habla vs. pausas
- **Qué indica**:
  - Alta velocidad → Ansiedad, urgencia, excitación
  - Baja velocidad → Calma, tristeza, reflexión

#### 4. **Speech Ratio (Proporción de Habla)**
- **Qué es**: Porcentaje del tiempo que hay habla activa (vs. pausas)
- **Cómo se calcula**: Frames con energía > percentil 30 / total de frames
- **Qué indica**:
  - Alto ratio → Habla continua, fluidez
  - Bajo ratio → Muchas pausas, posiblemente tristeza o reflexión

#### 5. **Spectral Features (Características Espectrales)**
- **Spectral Centroid**: "Brillantez" del sonido (frecuencias altas)
- **Spectral Rolloff**: Frecuencia donde se concentra el 85% de la energía
- **Zero Crossing Rate**: Actividad/ruido en la señal

### Paso 2: Normalización de Features

Las características se normalizan a valores entre 0 y 1 para comparación:

```python
# Energy: 0.01-0.5 → normalizado a 0-1
energy_norm = min(energy * 2, 1.0)

# Pitch: 80-400 Hz → normalizado a 0-1
pitch_norm = (pitch - 80) / 320

# Tempo: 1-5 palabras/seg → normalizado a 0-1
tempo_norm = min(tempo / 5.0, 1.0)
```

### Paso 3: Clasificación de Sentimiento

Se usan **reglas heurísticas** basadas en investigación en prosodia y emociones:

#### Reglas para Sentimiento POSITIVO:
- ✅ Alta energía (>0.4) + Alto pitch (>0.4) → +0.4 puntos
- ✅ Tempo moderado-alto (0.5-0.8) → +0.3 puntos
- ✅ Habla continua (speech_ratio >0.7) → +0.3 puntos

#### Reglas para Sentimiento NEGATIVO:
- ❌ Baja energía (<0.3) + Bajo pitch (<0.4) → +0.4 puntos
- ❌ Habla lenta (tempo <0.3) → +0.3 puntos
- ❌ Muchas pausas (speech_ratio <0.5) → +0.3 puntos

#### Reglas para Sentimiento NEUTRAL:
- ⚪ Valores intermedios en energía, pitch y tempo → +0.4 puntos
- ⚪ Tempo moderado (0.4-0.7) → +0.3 puntos
- ⚪ Speech ratio moderado (0.5-0.8) → +0.3 puntos

### Paso 4: Cálculo Final

Los scores se normalizan y se determina el sentimiento con mayor puntuación:

```python
# Normalizar scores
total = positive_score + negative_score + neutral_score
if total > 0:
    positive_score /= total
    negative_score /= total
    neutral_score /= total

# Determinar label y confianza
best_label = max(scores, key=scores.get)
best_score = scores[best_label]

if best_score > 0.6:
    confidence = 'high'
elif best_score > 0.4:
    confidence = 'medium'
else:
    confidence = 'low'
```

## Ejemplo Práctico

### Audio con Sentimiento Positivo:
```
Energy: 0.35 (alta)
Pitch: 220 Hz (alto, agudo)
Tempo: 3.2 palabras/seg (rápido)
Speech Ratio: 0.85 (habla continua)

Resultado:
- Positive: 0.65
- Neutral: 0.25
- Negative: 0.10
→ Label: positive (confidence: high)
```

### Audio con Sentimiento Negativo:
```
Energy: 0.12 (baja)
Pitch: 110 Hz (bajo, grave)
Tempo: 1.2 palabras/seg (lento)
Speech Ratio: 0.35 (muchas pausas)

Resultado:
- Positive: 0.15
- Neutral: 0.25
- Negative: 0.60
→ Label: negative (confidence: high)
```

## Optimizaciones Implementadas

1. **Limitación de duración**: Solo procesa 60 segundos del audio (suficiente para características globales)
2. **FFT optimizado**: Usa `rfft` (más rápido) y solo en ventanas de 1-2 segundos
3. **Cálculo de pitch optimizado**: Usa FFT en lugar de autocorrelación (O(n log n) vs O(n²))
4. **Vectorización**: Usa operaciones vectorizadas de NumPy en lugar de loops

## Ventajas vs. Análisis de Texto

| Aspecto | Análisis de Texto (FinBERT) | Análisis de Audio (Prosodia) |
|---------|------------------------------|------------------------------|
| **Información capturada** | Contenido semántico | Tono, velocidad, energía |
| **Ejemplo** | "Estoy bien" → neutral | Tono bajo + lento → negativo |
| **Fortaleza** | Entiende el significado | Captura emociones no verbales |
| **Limitación** | No captura sarcasmo/tono | No entiende el contenido |

## Método Híbrido (Recomendado)

El método híbrido combina ambos análisis:

```python
combined_score = text_score * text_weight + audio_score * audio_weight
```

**Ejemplo**:
- Texto: "Estoy muy contento" → FinBERT: positive (0.8)
- Audio: Tono bajo, energía baja → Prosodia: negative (0.6)
- Resultado combinado (50/50): neutral/positive (depende de los pesos)

Esto permite capturar tanto el **contenido** (texto) como la **expresión emocional** (audio).

## Configuración

En `config.json`:

```json
"sentiment_analysis": {
  "enabled": true,
  "method": "hybrid",        // 'text', 'audio', o 'hybrid'
  "text_weight": 0.5,         // Peso del análisis de texto
  "audio_weight": 0.5         // Peso del análisis de audio
}
```

## Referencias Científicas

Las reglas heurísticas están basadas en investigación en:
- **Prosodia y emociones**: Relación entre características acústicas y emociones
- **Análisis de voz**: Patrones de pitch, tempo y energía en diferentes emociones
- **Reconocimiento de emociones**: Estudios sobre detección de emociones desde audio

