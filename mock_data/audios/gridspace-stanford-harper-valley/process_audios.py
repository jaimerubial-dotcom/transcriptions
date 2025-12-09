import os
import subprocess
import tempfile
from pathlib import Path

agent_dir = "data/audio/agent"
caller_dir = "data/audio/caller"
output_dir = "merged_mp4"

os.makedirs(output_dir, exist_ok=True)

# obtener listas
agent_files = {f.replace(".wav", ""): f for f in os.listdir(agent_dir) if f.endswith(".wav")}
caller_files = {f.replace(".wav", ""): f for f in os.listdir(caller_dir) if f.endswith(".wav")}

common_ids = sorted(set(agent_files.keys()) & set(caller_files.keys()))

print(f"Encontradas {len(common_ids)} conversaciones emparejadas.")

for sid in common_ids:
    agent_path = os.path.join(agent_dir, agent_files[sid])
    caller_path = os.path.join(caller_dir, caller_files[sid])
    out_path = os.path.join(output_dir, f"{sid}.mp4")

    print(f"Procesando {sid}...")
    
    # Usar ffmpeg directamente para evitar problemas con pydub
    # ffmpeg puede manejar automáticamente diferencias de longitud
    try:
        # Comando ffmpeg para crear estéreo (L=agente, R=cliente)
        # -i agent.wav -i caller.wav: dos inputs
        # -filter_complex "[0:a][1:a]amerge=inputs=2[aout]": mezclar en estéreo
        # -map "[aout]": usar el audio mezclado
        # -c:a aac: codec AAC para MP4
        cmd = [
            'ffmpeg',
            '-i', agent_path,
            '-i', caller_path,
            '-filter_complex', '[0:a][1:a]amerge=inputs=2[aout]',
            '-map', '[aout]',
            '-c:a', 'aac',
            '-y',  # Sobrescribir si existe
            out_path
        ]
        
        # Ejecutar ffmpeg
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=True
        )
        
        print(f"  ✓ {sid}.mp4 creado exitosamente")
        
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Error procesando {sid}: {e}")
        print(f"  stderr: {e.stderr}")
    except FileNotFoundError:
        print("  ✗ Error: ffmpeg no está instalado o no está en el PATH")
        print("  Por favor instala ffmpeg: https://ffmpeg.org/download.html")
        break

print("\nConversaciones fusionadas y exportadas como MP4 en la carpeta 'merged_mp4/'.")
