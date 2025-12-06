# Audios de Conversaciones Bancarias

Esta carpeta contiene archivos de audio MP4 simulados de conversaciones bancarias en inglés y español.

## Categorías de Conversaciones

1. **onboarding** - Nuevo onboarding de clientes
   - Cuentas de inversión
   - Cuentas comerciales
   - Cuentas de ahorros

2. **transfers** - Clientes realizando transferencias
   - Transferencias internacionales
   - Transferencias nacionales
   - Pagos de facturas

3. **activity_report** - Conversaciones con banqueros que generan reportes de actividad
   - Consultas de inversión
   - Consultas de hipotecas
   - Consultas de crédito
   - Planificación financiera

4. **app_support** - Soporte sobre aplicaciones bancarias
   - Problemas de inicio de sesión
   - Transacciones no visibles
   - Problemas con transferencias
   - Configuración de notificaciones

5. **regulatory** - Documentación regulatoria
   - Actualizaciones KYC (Know Your Customer)
   - Información fiscal
   - Cumplimiento regulatorio

## Generación de Archivos

Para generar los archivos de audio, ejecuta:

```bash
python generate_bank_audios.py
```

El script generará archivos MP4 válidos para todas las conversaciones definidas.

### Opciones

```bash
# Regenerar todos los archivos (sobrescribir existentes)
python generate_bank_audios.py --force

# Generar solo una categoría
python generate_bank_audios.py --category onboarding

# Generar solo un idioma
python generate_bank_audios.py --language es

# Combinar opciones
python generate_bank_audios.py --category transfers --language en --force
```

## Notas

- Los archivos se generan usando Google Text-to-Speech (gTTS) y ffmpeg
- Requiere conexión a internet para generar los audios
- Los archivos MP4 se generan con el **moov atom en la posición correcta** (al principio)
- Esto asegura que los archivos sean válidos y puedan ser procesados correctamente por ffmpeg
- Los archivos se guardan con el formato: `{categoria}_{idioma}_{numero}_{titulo}.mp4`
- Requiere `ffmpeg` instalado y en el PATH
- Requiere el paquete Python `gtts` (instalado con `pip install gtts`)


