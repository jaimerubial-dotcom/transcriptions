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

El script generará archivos MP4 para todas las conversaciones definidas en el script.

## Notas

- Los archivos se generan usando Google Text-to-Speech (gTTS)
- Requiere conexión a internet para generar los audios
- Los archivos se guardan con el formato: `{categoria}_{idioma}_{numero}_{titulo}.mp4`
- Si ffmpeg no está disponible, los archivos se guardan como MP3 pero con extensión MP4


