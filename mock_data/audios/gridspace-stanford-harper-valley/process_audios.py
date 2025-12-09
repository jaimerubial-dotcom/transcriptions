import os
from pydub import AudioSegment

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

    agent_audio = AudioSegment.from_wav(agent_path)
    caller_audio = AudioSegment.from_wav(caller_path)

    # Alinear longitudes
    max_len = max(len(agent_audio), len(caller_audio))
    
    # Asegurar que ambos audios tengan exactamente max_len
    # Si son más cortos, agregar silencio al final
    # Si son más largos, truncar
    if len(agent_audio) < max_len:
        agent_audio = agent_audio + AudioSegment.silent(max_len - len(agent_audio))
    elif len(agent_audio) > max_len:
        agent_audio = agent_audio[:max_len]
    
    if len(caller_audio) < max_len:
        caller_audio = caller_audio + AudioSegment.silent(max_len - len(caller_audio))
    elif len(caller_audio) > max_len:
        caller_audio = caller_audio[:max_len]

    # Crear estéreo (L=agente, R=cliente)
    stereo = AudioSegment.from_mono_audiosegments(agent_audio, caller_audio)

    # Exportar a MP4
    out_path = os.path.join(output_dir, f"{sid}.mp4")
    stereo.export(out_path, format="mp4", codec="aac")

print(" Conversaciones fusionadas y exportadas como MP4 en la carpeta 'merged_mp4/'.")
