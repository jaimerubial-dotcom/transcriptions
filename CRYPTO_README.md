# Sistema de Encriptación de Configuración

Este documento explica cómo funciona el sistema de encriptación para passwords y secrets en `config.json`.

## 📋 Resumen

El sistema permite encriptar valores sensibles (passwords, secrets) en `config.json` para que puedan subirse al repositorio de forma segura. Los valores se desencriptan automáticamente en tiempo de ejecución.

## 🔐 Valores que se Encriptan

Los siguientes valores pueden estar encriptados en `config.json`:

1. **`singlestore.password`** - Password de SingleStore
2. **`connectapi.client_secret`** - Client Secret de ConnectAPI
3. **`mock_server.credentials`** - Diccionario con credenciales del mock server (client_id: client_secret)

## 🔑 Clave de Encriptación

### Generación de Clave

Para generar una nueva clave de encriptación:

```bash
python -c "from crypto_utils import generate_encryption_key; print(generate_encryption_key())"
```

O usar el script interactivo:

```bash
python encrypt_config.py
```

### Almacenamiento de la Clave

La clave se puede almacenar de dos formas (en orden de prioridad):

#### Opción 1: Variable de Entorno (Recomendado para Producción)

```bash
# Linux/Mac
export ENCRYPTION_KEY="tu_clave_en_base64_aqui"

# Windows (PowerShell)
$env:ENCRYPTION_KEY="tu_clave_en_base64_aqui"

# Windows (CMD)
set ENCRYPTION_KEY=tu_clave_en_base64_aqui
```

#### Opción 2: Archivo `.encryption_key`

Crear un archivo `.encryption_key` en el directorio raíz del proyecto con la clave en base64:

```bash
echo "tu_clave_en_base64_aqui" > .encryption_key
```

**⚠️ IMPORTANTE**: El archivo `.encryption_key` NO debe subirse al repositorio. Asegúrate de que esté en `.gitignore`.

## 🔒 Encriptar Valores

### Método 1: Script Interactivo (Recomendado)

```bash
python encrypt_config.py
```

El script:
1. Verifica que existe una clave de encriptación
2. Pregunta qué valores encriptar
3. Crea un backup de `config.json` antes de modificar
4. Encripta los valores seleccionados
5. Guarda los cambios

### Método 2: Manualmente

```python
from crypto_utils import encrypt_value

# Encriptar un valor
encrypted = encrypt_value("mi_password_secreto")
print(encrypted)  # ENCRYPTED:gAAAAABh...

# Luego editar config.json manualmente y reemplazar el valor
```

## 🔓 Desencriptación Automática

Los valores se desencriptan **automáticamente** cuando se carga la configuración:

```python
from config import get_config

config = get_config()

# Estos valores ya están desencriptados automáticamente
password = config.singlestore_password  # Valor desencriptado
secret = config.connectapi_client_secret  # Valor desencriptado
```

**No necesitas hacer nada especial** - la desencriptación ocurre automáticamente en `config.py`.

## 📝 Formato de Valores Encriptados

Los valores encriptados tienen el prefijo `ENCRYPTED:`:

```json
{
  "singlestore": {
    "password": "ENCRYPTED:gAAAAABh..."
  },
  "connectapi": {
    "client_secret": "ENCRYPTED:gAAAAABh..."
  },
  "mock_server": {
    "credentials": {
      "test_client": "ENCRYPTED:gAAAAABh..."
    }
  }
}
```

## 🛠️ Flujo de Trabajo

### Primera Vez (Setup)

1. **Generar clave de encriptación:**
   ```bash
   python encrypt_config.py
   # Si no hay clave, el script te preguntará si quieres generar una
   ```

2. **Guardar la clave de forma segura:**
   - Opción A: Variable de entorno (recomendado)
   - Opción B: Archivo `.encryption_key` (NO hacer commit)

3. **Encriptar valores en config.json:**
   ```bash
   python encrypt_config.py
   ```

4. **Verificar que funciona:**
   ```python
   from config import get_config
   config = get_config()
   print(config.singlestore_password)  # Debe mostrar el valor desencriptado
   ```

### Agregar Nuevos Valores Encriptados

1. Editar `config.json` y agregar el valor encriptado:
   ```json
   {
     "singlestore": {
       "password": "ENCRYPTED:gAAAAABh..."
     }
   }
   ```

2. O usar el script:
   ```bash
   python encrypt_config.py
   ```

### Cambiar un Valor Encriptado

1. Desencriptar el valor actual (si lo necesitas):
   ```python
   from crypto_utils import decrypt_value
   decrypted = decrypt_value("ENCRYPTED:gAAAAABh...")
   ```

2. Modificar el valor

3. Encriptar el nuevo valor:
   ```python
   from crypto_utils import encrypt_value
   new_encrypted = encrypt_value("nuevo_password")
   ```

4. Actualizar `config.json`

## 🔒 Seguridad

### ✅ Buenas Prácticas

1. **Nunca hacer commit de:**
   - `.encryption_key`
   - Valores sin encriptar en `config.json`
   - La clave de encriptación en código

2. **Usar variables de entorno en producción:**
   - Más seguro que archivos
   - Fácil de rotar
   - No queda en el sistema de archivos

3. **Rotar claves periódicamente:**
   - Si una clave se compromete, generar una nueva
   - Re-encriptar todos los valores con la nueva clave

4. **Backups:**
   - El script `encrypt_config.py` crea backups automáticamente
   - Guarda backups de `.encryption_key` de forma segura

### ⚠️ Advertencias

1. **Sin la clave, NO puedes desencriptar:**
   - Guarda la clave de forma segura
   - Considera usar un gestor de secretos (AWS Secrets Manager, HashiCorp Vault, etc.)

2. **La clave es simétrica:**
   - La misma clave encripta y desencripta
   - Si alguien tiene la clave, puede desencriptar todo

3. **No encriptar en desarrollo local:**
   - Puedes dejar valores sin encriptar en desarrollo
   - Solo encriptar antes de hacer commit

## 🐛 Troubleshooting

### Error: "No se encontró clave de encriptación"

**Solución:** Establece la variable de entorno o crea el archivo `.encryption_key`:
```bash
export ENCRYPTION_KEY="tu_clave"
```

### Error: "Error desencriptando valor"

**Causa:** La clave de encriptación no coincide con la usada para encriptar.

**Solución:** Verifica que estés usando la misma clave que se usó para encriptar.

### Los valores no se desencriptan

**Causa:** `crypto_utils` no está disponible o hay un error en la importación.

**Solución:** 
1. Instala `cryptography`: `pip install cryptography`
2. Verifica que `crypto_utils.py` esté en el directorio raíz

## 📚 Referencias

- [cryptography - Fernet](https://cryptography.io/en/latest/fernet/)
- [Fernet Specification](https://github.com/fernet/spec/blob/master/Spec.md)

