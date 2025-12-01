"""
Script para crear archivos MP4 placeholder (vacíos) para testing
Estos archivos pueden ser reemplazados después con audios reales generados con gTTS
"""

from pathlib import Path
import struct

# Crear carpeta
audios_dir = Path("audios")
audios_dir.mkdir(exist_ok=True)

# Lista de archivos a crear basados en las conversaciones
files_to_create = [
    # Onboarding
    "onboarding_en_01_New_Client_Onboarding_Investment.mp4",
    "onboarding_en_02_New_Client_Onboarding_Business.mp4",
    "onboarding_en_03_New_Client_Onboarding_Savings.mp4",
    "onboarding_es_01_Onboarding_Nuevo_Cliente_Ahorros.mp4",
    "onboarding_es_02_Onboarding_Nuevo_Cliente_Corriente.mp4",
    
    # Transfers
    "transfers_en_01_Client_Transfer_International.mp4",
    "transfers_en_02_Client_Transfer_Domestic.mp4",
    "transfers_es_01_Transferencia_Cliente_Nacional.mp4",
    "transfers_es_02_Transferencia_Cliente_Pago.mp4",
    
    # Activity Report
    "activity_report_en_01_Banker_Activity_Investment_Consultation.mp4",
    "activity_report_en_02_Banker_Activity_Mortgage_Consultation.mp4",
    "activity_report_es_01_Reporte_Actividad_Credito.mp4",
    "activity_report_es_02_Reporte_Actividad_Planificacion.mp4",
    
    # App Support
    "app_support_en_01_App_Support_Login_Issues.mp4",
    "app_support_en_02_App_Support_Transaction_Not_Showing.mp4",
    "app_support_es_01_Soporte_App_Transferencia.mp4",
    "app_support_es_02_Soporte_App_Notificaciones.mp4",
    
    # Regulatory
    "regulatory_en_01_Regulatory_Documentation_KYC.mp4",
    "regulatory_en_02_Regulatory_Documentation_Tax.mp4",
    "regulatory_es_01_Documentacion_Regulatoria_KYC.mp4",
    "regulatory_es_02_Documentacion_Regulatoria_Fiscal.mp4",
]

print("=" * 60)
print("Creando archivos MP4 placeholder para testing")
print("=" * 60)
print()

created = 0
skipped = 0

for filename in files_to_create:
    filepath = audios_dir / filename
    
    if filepath.exists():
        print(f"⚠ Ya existe: {filename}")
        skipped += 1
        continue
    
    # Crear un archivo MP4 mínimo válido (solo header, sin audio real)
    # Esto es suficiente para que el servidor mock funcione
    try:
        # Escribir un archivo pequeño que simule un MP4
        # En la práctica, estos serían reemplazados por archivos reales generados con gTTS
        with open(filepath, 'wb') as f:
            # Escribir algunos bytes para que el archivo exista
            # (un MP4 real tendría headers, pero para testing esto es suficiente)
            f.write(b'MP4_PLACEHOLDER_' + b'0' * 1000)  # ~1KB placeholder
        
        created += 1
        print(f"✓ Creado: {filename}")
    except Exception as e:
        print(f"✗ Error creando {filename}: {e}")

print()
print("=" * 60)
print(f"Resumen:")
print(f"  ✓ Creados: {created}")
print(f"  ⚠ Omitidos (ya existían): {skipped}")
print("=" * 60)
print()
print("NOTA: Estos son archivos placeholder.")
print("Para generar audios reales, ejecuta:")
print("  python generate_audios_improved.py")
print()
print("O instala gTTS y genera los audios manualmente:")
print("  pip install gtts")
print("  python generate_audios_improved.py")

