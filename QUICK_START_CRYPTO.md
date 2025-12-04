# Guía Rápida: Encriptación de Passwords

## 📋 Resumen

El archivo `.encryption_key` **no existe todavía** - esto es normal. Se crea cuando generas una clave de encriptación.

## 🚀 Pasos Rápidos

### 1. Instalar dependencia

```bash
pip install cryptography
```

### 2. Generar clave de encriptación

**Opción A: Script interactivo (Recomendado)**
```bash
python generate_encryption_key.py
```

**Opción B: Manualmente**
```bash
python -c "from crypto_utils import generate_encryption_key; print(generate_encryption_key())"
```

Esto mostrará una clave como: `gAAAAABh...` (base64)

### 3. Guardar la clave

**Opción 1: Variable de entorno (Recomendado para producción)**

```bash
# Linux/Mac
export ENCRYPTION_KEY="tu_clave_generada_aqui"

# Windows PowerShell
$env:ENCRYPTION_KEY="tu_clave_generada_aqui"

# Windows CMD
set ENCRYPTION_KEY=tu_clave_generada_aqui
```

**Opción 2: Archivo .encryption_key**

```bash
# Crear el archivo con la clave
echo "tu_clave_generada_aqui" > .encryption_key
```

**⚠️ IMPORTANTE**: El archivo `.encryption_key` está en `.gitignore` y NO se subirá al repositorio.

### 4. Encriptar valores en config.json

```bash
python encrypt_config.py
```

El script:
- Te preguntará qué valores encriptar
- Creará un backup de `config.json`
- Guardará los valores encriptados

## 🔍 Ver archivos ocultos (si usas Windows)

Los archivos que empiezan con `.` (como `.encryption_key`) son archivos ocultos.

**En Windows Explorer:**
1. Ve a la pestaña "Ver"
2. Marca "Elementos ocultos"

**En PowerShell:**
```powershell
Get-ChildItem -Force
```

**En CMD:**
```cmd
dir /a
```

## ✅ Verificar que funciona

```python
from config import get_config

config = get_config()
# Estos valores ya están desencriptados automáticamente
print(config.singlestore_password)
print(config.connectapi_client_secret)
```

## 📝 Notas

- **No necesitas el archivo `.encryption_key`** si usas variable de entorno
- El archivo solo se crea si eliges guardarlo en el script
- La variable de entorno tiene prioridad sobre el archivo
- Sin la clave, NO puedes desencriptar los valores

