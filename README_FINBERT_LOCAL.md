# Configuración de FinBERT Local

## Si tienes FinBERT descargado localmente

Si ya tienes el modelo FinBERT descargado localmente (ya sea el modelo base o un modelo fine-tuneado), puedes configurarlo así:

### Configuración en `config.json`:

```json
{
  "models": {
    "classification": {
      "method": "finbert",
      "finbert": {
        "base_model": "ProsusAI/finbert",
        "model_path": "/ruta/a/tu/modelo/finbert",
        "use_finetuned": false
      }
    }
  }
}
```

### Opciones:

1. **Modelo Base Local** (solo sentimiento, no útil para categorías bancarias):
   ```json
   {
     "model_path": "/ruta/a/finbert-base",
     "use_finetuned": false
   }
   ```
   - El sistema cargará el modelo desde la ruta local
   - **Advertencia**: Este modelo solo clasifica sentimiento (positive/negative/neutral), no nuestras categorías bancarias
   - Si lo usas, el sistema mostrará un warning y retornará 'unknown' para las categorías

2. **Modelo Fine-tuneado Local** (recomendado):
   ```json
   {
     "model_path": "/ruta/a/finbert-finetuned",
     "use_finetuned": true
   }
   ```
   - El sistema cargará el modelo fine-tuneado desde la ruta local
   - Este modelo debe estar entrenado con nuestras 10 categorías bancarias
   - Funcionará correctamente para clasificación bancaria

### Verificación de la Ruta

El sistema verifica que la ruta existe antes de intentar cargar:
- Si la ruta es absoluta (empieza con `/`): se usa directamente
- Si la ruta es relativa: se construye desde `root_directory` en config.json

### Ejemplo de Rutas

```json
{
  "models": {
    "classification": {
      "method": "finbert",
      "finbert": {
        "model_path": "/data/scr/transcriptions/models/finbert",
        "use_finetuned": false
      }
    }
  }
}
```

O si está en un subdirectorio del proyecto:

```json
{
  "root_directory": "/data/scr/transcriptions",
  "models": {
    "classification": {
      "method": "finbert",
      "finbert": {
        "model_path": "models/finbert",
        "use_finetuned": false
      }
    }
  }
}
```

### Estructura Esperada del Modelo Local

El directorio del modelo debe contener:
- `config.json` - Configuración del modelo
- `pytorch_model.bin` o `model.safetensors` - Pesos del modelo
- `tokenizer_config.json` - Configuración del tokenizer
- `vocab.json` - Vocabulario
- `merges.txt` - (si aplica)

### Troubleshooting

**Error: "Model not found"**
- Verifica que la ruta en `model_path` es correcta
- Verifica que el directorio contiene los archivos del modelo
- Verifica permisos de lectura en el directorio

**Warning: "Base model is only for sentiment"**
- Normal si usas `use_finetuned: false`
- El modelo base no puede clasificar nuestras categorías bancarias
- Solución: Haz fine-tuning o usa `method: "zero-shot"`

**Modelo se carga pero clasifica como 'unknown'**
- Probablemente estás usando el modelo base (solo sentimiento)
- Verifica que `use_finetuned: true` si tienes un modelo fine-tuneado
- Verifica que el modelo fine-tuneado tiene las 10 categorías bancarias




