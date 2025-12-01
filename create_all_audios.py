#!/usr/bin/env python3
"""Crear todos los archivos MP4 placeholder"""
from pathlib import Path

audios_dir = Path("audios")
audios_dir.mkdir(exist_ok=True)

files = [
    "onboarding_en_01_New_Client_Onboarding_Investment.mp4",
    "onboarding_en_02_New_Client_Onboarding_Business.mp4",
    "onboarding_en_03_New_Client_Onboarding_Savings.mp4",
    "onboarding_es_01_Onboarding_Nuevo_Cliente_Ahorros.mp4",
    "onboarding_es_02_Onboarding_Nuevo_Cliente_Corriente.mp4",
    "transfers_en_01_Client_Transfer_International.mp4",
    "transfers_en_02_Client_Transfer_Domestic.mp4",
    "transfers_es_01_Transferencia_Cliente_Nacional.mp4",
    "transfers_es_02_Transferencia_Cliente_Pago.mp4",
    "activity_report_en_01_Banker_Activity_Investment_Consultation.mp4",
    "activity_report_en_02_Banker_Activity_Mortgage_Consultation.mp4",
    "activity_report_es_01_Reporte_Actividad_Credito.mp4",
    "activity_report_es_02_Reporte_Actividad_Planificacion.mp4",
    "app_support_en_01_App_Support_Login_Issues.mp4",
    "app_support_en_02_App_Support_Transaction_Not_Showing.mp4",
    "app_support_es_01_Soporte_App_Transferencia.mp4",
    "app_support_es_02_Soporte_App_Notificaciones.mp4",
    "regulatory_en_01_Regulatory_Documentation_KYC.mp4",
    "regulatory_en_02_Regulatory_Documentation_Tax.mp4",
    "regulatory_es_01_Documentacion_Regulatoria_KYC.mp4",
    "regulatory_es_02_Documentacion_Regulatoria_Fiscal.mp4",
]

created = 0
for fname in files:
    fpath = audios_dir / fname
    if not fpath.exists():
        try:
            fpath.write_bytes(b'MP4_PLACEHOLDER_' + b'0' * 1000)
            created += 1
            print(f"Creado: {fname}")
        except Exception as e:
            print(f"Error creando {fname}: {e}")

print(f"\nTotal: {created} archivos creados de {len(files)}")
print(f"Ubicacion: {audios_dir.absolute()}")

