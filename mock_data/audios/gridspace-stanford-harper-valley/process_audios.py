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
    # Usar método más seguro que evita problemas con slices de pydub
    agent_len = len(agent_audio)
    caller_len = len(caller_audio)
    
    # Para agent_audio: usar raw_audio_data para evitar problemas con slices
    if agent_len < max_len:
        # Agregar silencio al final
        silence_duration = max_len - agent_len
        agent_audio = agent_audio + AudioSegment.silent(duration=silence_duration)
    elif agent_len > max_len:
        # Truncar usando raw_audio_data para evitar problemas de asignación de arrays
        # Convertir a raw audio, truncar, y recrear
        raw_audio = agent_audio.raw_data
        frame_rate = agent_audio.frame_rate
        channels = agent_audio.channels
        sample_width = agent_audio.sample_width
        
        # Calcular bytes necesarios para max_len
        bytes_per_ms = frame_rate * channels * sample_width / 1000.0
        max_bytes = int(max_len * bytes_per_ms)
        
        # Truncar raw audio
        truncated_raw = raw_audio[:max_bytes]
        
        # Recrear AudioSegment desde raw audio truncado
        agent_audio = AudioSegment(
            data=truncated_raw,
            sample_width=sample_width,
            frame_rate=frame_rate,
            channels=channels
        )
    
    # Para caller_audio: mismo método
    if caller_len < max_len:
        # Agregar silencio al final
        silence_duration = max_len - caller_len
        caller_audio = caller_audio + AudioSegment.silent(duration=silence_duration)
    elif caller_len > max_len:
        # Truncar usando raw_audio_data
        raw_audio = caller_audio.raw_data
        frame_rate = caller_audio.frame_rate
        channels = caller_audio.channels
        sample_width = caller_audio.sample_width
        
        # Calcular bytes necesarios para max_len
        bytes_per_ms = frame_rate * channels * sample_width / 1000.0
        max_bytes = int(max_len * bytes_per_ms)
        
        # Truncar raw audio
        truncated_raw = raw_audio[:max_bytes]
        
        # Recrear AudioSegment desde raw audio truncado
        caller_audio = AudioSegment(
            data=truncated_raw,
            sample_width=sample_width,
            frame_rate=frame_rate,
            channels=channels
        )

    # Crear estéreo (L=agente, R=cliente)
    stereo = AudioSegment.from_mono_audiosegments(agent_audio, caller_audio)

    # Exportar a MP4
    out_path = os.path.join(output_dir, f"{sid}.mp4")
    stereo.export(out_path, format="mp4", codec="aac")

print(" Conversaciones fusionadas y exportadas como MP4 en la carpeta 'merged_mp4/'.")
