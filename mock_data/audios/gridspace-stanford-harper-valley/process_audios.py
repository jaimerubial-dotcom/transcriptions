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
    # Usar método que evita problemas con slices y raw_data
    agent_len = len(agent_audio)
    caller_len = len(caller_audio)
    
    # Para agent_audio
    if agent_len < max_len:
        # Agregar silencio al final
        silence_duration = max_len - agent_len
        agent_audio = agent_audio + AudioSegment.silent(duration=silence_duration)
    elif agent_len > max_len:
        # Truncar usando método que alinea correctamente con frames
        # El problema está en que raw_data necesita estar alineado con frame_size
        frame_rate = agent_audio.frame_rate
        channels = agent_audio.channels
        sample_width = agent_audio.sample_width
        frame_size = channels * sample_width
        
        # Calcular número exacto de frames para max_len
        frames_needed = int(frame_rate * max_len / 1000.0)
        bytes_needed = frames_needed * frame_size
        
        # Obtener raw_data y truncar alineado con frame_size
        raw_audio = agent_audio.raw_data
        # Asegurar que truncamos a un múltiplo de frame_size
        aligned_bytes = (bytes_needed // frame_size) * frame_size
        
        # Truncar raw audio alineado
        truncated_raw = raw_audio[:aligned_bytes]
        
        # Recrear AudioSegment - usar _spawn para evitar problemas internos
        agent_audio = agent_audio._spawn(
            truncated_raw,
            overrides={"frame_rate": frame_rate}
        )
    
    # Para caller_audio: mismo método
    if caller_len < max_len:
        # Agregar silencio al final
        silence_duration = max_len - caller_len
        caller_audio = caller_audio + AudioSegment.silent(duration=silence_duration)
    elif caller_len > max_len:
        # Truncar usando método que alinea correctamente con frames
        frame_rate = caller_audio.frame_rate
        channels = caller_audio.channels
        sample_width = caller_audio.sample_width
        frame_size = channels * sample_width
        
        # Calcular número exacto de frames para max_len
        frames_needed = int(frame_rate * max_len / 1000.0)
        bytes_needed = frames_needed * frame_size
        
        # Obtener raw_data y truncar alineado con frame_size
        raw_audio = caller_audio.raw_data
        # Asegurar que truncamos a un múltiplo de frame_size
        aligned_bytes = (bytes_needed // frame_size) * frame_size
        
        # Truncar raw audio alineado
        truncated_raw = raw_audio[:aligned_bytes]
        
        # Recrear AudioSegment - usar _spawn para evitar problemas internos
        caller_audio = caller_audio._spawn(
            truncated_raw,
            overrides={"frame_rate": frame_rate}
        )

    # Crear estéreo (L=agente, R=cliente)
    stereo = AudioSegment.from_mono_audiosegments(agent_audio, caller_audio)

    # Exportar a MP4
    out_path = os.path.join(output_dir, f"{sid}.mp4")
    stereo.export(out_path, format="mp4", codec="aac")

print(" Conversaciones fusionadas y exportadas como MP4 en la carpeta 'merged_mp4/'.")
