# Extracción de Entidades y Conceptos

Este módulo implementa extracción de entidades nombradas (NER) y conceptos financieros usando **SpaCy** para conversaciones bancarias en español.

## Características

- **Extracción de entidades estándar**: Personas (PER), Organizaciones (ORG), Ubicaciones (LOC), etc.
- **Extracción personalizada para dominio bancario**:
  - Montos de dinero (USD, EUR, pesos, colones, etc.)
  - Números de cuenta, tarjetas, IBAN, SWIFT
  - Productos financieros (cuentas, préstamos, tarjetas, seguros, etc.)

## Instalación

### 1. Instalar SpaCy

```bash
pip install spacy
```

### 2. Descargar modelo de español

Elige uno de los siguientes modelos según tus necesidades:

**Modelo pequeño (rápido, menos preciso):**
```bash
python -m spacy download es_core_news_sm
```

**Modelo mediano (balanceado):**
```bash
python -m spacy download es_core_news_md
```

**Modelo grande (más preciso, más lento):**
```bash
python -m spacy download es_core_news_lg
```

### 3. Configuración

En `config.json`, configura el modelo y opciones:

```json
{
  "entity_extraction": {
    "model": "es_core_news_lg",
    "include_custom_extraction": true
  },
  "workflow": {
    "steps": {
      "entity_extraction": {
        "enabled": true,
        "_description": "Extrae entidades nombradas, montos, números de cuenta y productos financieros usando SpaCy"
      }
    }
  }
}
```

## Uso

La extracción de entidades se ejecuta automáticamente durante el procesamiento de audio si está habilitada en el workflow.

### Habilitar/Deshabilitar

Para habilitar o deshabilitar la extracción de entidades, edita `config.json`:

```json
{
  "workflow": {
    "steps": {
      "entity_extraction": {
        "enabled": true  // o false para deshabilitar
      }
    }
  }
}
```

## Entidades Extraídas

### Entidades Estándar (SpaCy)

- **PER**: Personas (nombres de clientes, empleados)
- **ORG**: Organizaciones (nombres de empresas, bancos)
- **LOC**: Ubicaciones (ciudades, países)
- **MISC**: Misceláneas

### Entidades Personalizadas (Dominio Bancario)

- **Montos de dinero**: Detecta montos en diferentes monedas ($1000, €500, 1000 dólares, etc.)
- **Números de cuenta/tarjeta**: Detecta números de cuenta, tarjetas de crédito/débito, IBAN, SWIFT
- **Productos financieros**: Identifica productos mencionados (cuentas, préstamos, tarjetas, seguros, etc.)

## Resultados

Los resultados de la extracción de entidades se incluyen automáticamente en el archivo Markdown generado, en una sección dedicada que incluye:

- Resumen estadístico de entidades encontradas
- Entidades agrupadas por tipo
- Montos de dinero detectados
- Productos financieros mencionados
- Números de cuenta/tarjeta (enmascarados por privacidad)

## Ejemplo de Uso Programático

```python
from extract_entities import extract_entities, format_entities_summary

text = """
Buenos días, mi nombre es Juan Pérez y tengo una cuenta corriente número 1234567890.
Quisiera consultar el saldo de mi cuenta y también transferir $5000 a la cuenta de María González.
Mi tarjeta de crédito tiene el número 4532-1234-5678-9010.
También tengo un préstamo hipotecario de €200,000 con ustedes.
"""

# Extraer entidades
result = extract_entities(
    text=text,
    model_name="es_core_news_lg",
    include_custom=True
)

# Formatear resumen
summary = format_entities_summary(result)
print(summary)
```

## Rendimiento

- **Modelo pequeño (es_core_news_sm)**: ~10,000 palabras/segundo (CPU)
- **Modelo mediano (es_core_news_md)**: ~5,000 palabras/segundo (CPU)
- **Modelo grande (es_core_news_lg)**: ~2,000 palabras/segundo (CPU)

Para conversaciones bancarias típicas (5-30 minutos), el modelo grande procesa en menos de 1 segundo.

## Notas

- Los números de cuenta y tarjetas se detectan pero se enmascaran en el output final por privacidad
- La extracción personalizada puede detectar patrones específicos del dominio bancario que SpaCy estándar no detecta
- El modelo se carga una vez y se cachea en memoria para mejor rendimiento

## Troubleshooting

### Error: "Model 'es_core_news_lg' not found"

Instala el modelo con:
```bash
python -m spacy download es_core_news_lg
```

### Error: "spacy no está instalado"

Instala SpaCy:
```bash
pip install spacy
```

### El modelo grande es muy lento

Usa el modelo pequeño o mediano en `config.json`:
```json
{
  "entity_extraction": {
    "model": "es_core_news_sm"
  }
}
```



