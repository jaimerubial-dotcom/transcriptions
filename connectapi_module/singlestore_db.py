"""
Módulo para manejar la conexión y operaciones con SingleStore DB
Persiste los datos obtenidos del API de ConnectAPI

IMPORTANTE: SingleStore es case-sensitive. Todos los nombres de tablas y columnas
deben coincidir exactamente con los definidos en los DDLs (sql_ddl/).
"""

import singlestoredb as s2
import json
from typing import Dict, List, Optional, Any, TYPE_CHECKING
from datetime import datetime

# Import con fallback para compatibilidad Windows/Linux
try:
    from .config import ConnectAPIConfig
except ImportError:
    # Fallback para cuando se ejecuta como script o path diferente
    try:
        from connectapi_module.config import ConnectAPIConfig
    except ImportError:
        import sys
        from pathlib import Path
        # Agregar el directorio padre al path si es necesario
        module_dir = Path(__file__).parent.parent
        if str(module_dir) not in sys.path:
            sys.path.insert(0, str(module_dir))
        from connectapi_module.config import ConnectAPIConfig


class SingleStoreDB:
    """Clase para manejar operaciones con SingleStore"""
    
    def __init__(self, config):
        """
        Inicializa la conexión a SingleStore
        
        Args:
            config: Instancia de ConnectAPIConfig con la configuración
        """
        # Verificar que config sea una instancia de ConnectAPIConfig
        if not isinstance(config, ConnectAPIConfig):
            raise TypeError(f"config debe ser una instancia de ConnectAPIConfig, recibido: {type(config)}")
        self.config = config
        self.connection = None
    
    def connect(self):
        """
        Establece conexión con SingleStore
        
        NOTA: El nombre de la base de datos debe coincidir exactamente (case-sensitive)
        con el definido en la configuración y en los DDLs.
        """
        try:
            # Usar el nombre exacto de la base de datos (case-sensitive)
            db_name = self.config.singlestore_database
            self.connection = s2.connect(
                host=self.config.singlestore_host,
                port=self.config.singlestore_port,
                user=self.config.singlestore_user,
                password=self.config.singlestore_password,
                database=db_name  # Case-sensitive: debe coincidir exactamente con CREATE DATABASE
            )
            return True
        except Exception as e:
            raise ConnectionError(f"Error conectando a SingleStore: {e}")
    
    def disconnect(self):
        """Cierra la conexión con SingleStore"""
        if self.connection:
            self.connection.close()
            self.connection = None
    
    def execute_query(self, query: str, params: Optional[tuple] = None) -> List[Dict]:
        """
        Ejecuta una consulta SELECT y retorna resultados
        
        Args:
            query: Query SQL
            params: Parámetros para la query (opcional)
            
        Returns:
            List[Dict]: Resultados de la consulta
        """
        if not self.connection:
            self.connect()
        
        cursor = self.connection.cursor(dictionary=True)
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            return cursor.fetchall()
        finally:
            cursor.close()
    
    def execute_insert(self, query: str, params: Optional[tuple] = None) -> int:
        """
        Ejecuta una inserción y retorna el ID generado o número de filas afectadas
        
        Args:
            query: Query SQL INSERT
            params: Parámetros para la query
            
        Returns:
            int: ID del registro insertado (para tablas con auto-increment) o número de filas afectadas
        """
        if not self.connection:
            self.connect()
        
        cursor = self.connection.cursor()
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            self.connection.commit()
            # Para tablas con auto-increment, lastrowid retorna el ID generado
            # Para tablas sin auto-increment, lastrowid puede ser 0, pero rowcount indica filas afectadas
            # Retornamos lastrowid si es > 0, sino rowcount (que siempre será >= 0)
            result = cursor.lastrowid if cursor.lastrowid > 0 else cursor.rowcount
            return result if result > 0 else 1  # Retornar al menos 1 si la inserción fue exitosa
        except Exception as e:
            self.connection.rollback()
            raise Exception(f"Error en inserción: {e}")
        finally:
            cursor.close()
    
    def execute_batch_insert(self, query: str, params_list: List[tuple]) -> int:
        """
        Ejecuta múltiples inserciones en batch
        
        Args:
            query: Query SQL INSERT
            params_list: Lista de tuplas de parámetros
            
        Returns:
            int: Número de registros insertados
        """
        if not self.connection:
            self.connect()
        
        cursor = self.connection.cursor()
        try:
            cursor.executemany(query, params_list)
            self.connection.commit()
            return cursor.rowcount
        except Exception as e:
            self.connection.rollback()
            raise Exception(f"Error en inserción batch: {e}")
        finally:
            cursor.close()
    
    # ========================================================================
    # Métodos específicos para persistir datos del API
    # ========================================================================
    
    def insert_interaction(self, interaction: Dict) -> int:
        """
        Inserta o actualiza una interacción/llamada
        
        Args:
            interaction: Diccionario con datos de la interacción
            
        Returns:
            int: ID del registro insertado/actualizado
            
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/02_create_interactions_table.sql
        """
        query = """
        INSERT INTO interactions (
            interaction_id, call_id, external_call_id, title, category, language,
            start_time, start_datetime, timestamp, duration, duration_seconds,
            direction, status, file_path, file_name, file_size, file_size_bytes,
            transcript, has_recording, has_transcript, os_login, user_id, user_name,
            complete_id, created_at, updated_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            title = VALUES(title),
            category = VALUES(category),
            language = VALUES(language),
            start_time = VALUES(start_time),
            start_datetime = VALUES(start_datetime),
            timestamp = VALUES(timestamp),
            duration = VALUES(duration),
            duration_seconds = VALUES(duration_seconds),
            direction = VALUES(direction),
            status = VALUES(status),
            file_path = VALUES(file_path),
            file_name = VALUES(file_name),
            file_size = VALUES(file_size),
            file_size_bytes = VALUES(file_size_bytes),
            transcript = VALUES(transcript),
            has_recording = VALUES(has_recording),
            has_transcript = VALUES(has_transcript),
            os_login = VALUES(os_login),
            user_id = VALUES(user_id),
            user_name = VALUES(user_name),
            complete_id = VALUES(complete_id),
            updated_at = VALUES(updated_at)
        """
        
        params = (
            interaction.get('id') or interaction.get('interactionId') or interaction.get('callId'),
            interaction.get('callId') or interaction.get('id'),
            interaction.get('externalCallId'),
            interaction.get('title'),
            interaction.get('category'),
            interaction.get('language'),
            interaction.get('startTime'),
            interaction.get('startDateTime'),
            interaction.get('timestamp'),
            interaction.get('duration'),
            interaction.get('durationSeconds'),
            interaction.get('direction'),
            interaction.get('status'),
            interaction.get('filePath'),
            interaction.get('fileName'),
            interaction.get('fileSize'),
            interaction.get('fileSizeBytes'),
            interaction.get('transcript'),
            interaction.get('hasRecording', False),
            interaction.get('hasTranscript', False),
            interaction.get('osLogin'),
            interaction.get('userId'),
            interaction.get('userName'),
            interaction.get('completeId'),
            interaction.get('createdAt') or datetime.now().isoformat(),
            interaction.get('updatedAt') or datetime.now().isoformat()
        )
        
        return self.execute_insert(query, params)
    
    def insert_user(self, user: Dict) -> int:
        """
        Inserta o actualiza un usuario
        
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/03_create_users_table.sql
        """
        query = """
        INSERT INTO users (
            user_id, os_login, user_name, email, domain, role, status, created_at, last_login
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            user_name = VALUES(user_name),
            email = VALUES(email),
            domain = VALUES(domain),
            role = VALUES(role),
            status = VALUES(status),
            last_login = VALUES(last_login)
        """
        
        params = (
            user.get('userId'),
            user.get('osLogin'),
            user.get('userName'),
            user.get('email'),
            user.get('domain'),
            user.get('role'),
            user.get('status'),
            user.get('createdAt') or datetime.now().isoformat(),
            user.get('lastLogin')
        )
        
        return self.execute_insert(query, params)
    
    def insert_group(self, group: Dict) -> int:
        """
        Inserta o actualiza un grupo
        
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/04_create_groups_table.sql
        """
        query = """
        INSERT INTO groups (
            group_id, group_name, description, created_at
        ) VALUES (
            %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            group_name = VALUES(group_name),
            description = VALUES(description)
        """
        
        params = (
            group.get('groupId'),
            group.get('groupName'),
            group.get('description'),
            group.get('createdAt') or datetime.now().isoformat()
        )
        
        return self.execute_insert(query, params)
    
    def insert_profile(self, profile: Dict) -> int:
        """
        Inserta o actualiza un perfil
        
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/05_create_profiles_table.sql
        """
        query = """
        INSERT INTO profiles (
            profile_id, profile_name, description, created_at
        ) VALUES (
            %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            profile_name = VALUES(profile_name),
            description = VALUES(description)
        """
        
        params = (
            profile.get('profileId'),
            profile.get('profileName'),
            profile.get('description'),
            profile.get('createdAt') or datetime.now().isoformat()
        )
        
        return self.execute_insert(query, params)
    
    def insert_recording(self, recording: Dict) -> int:
        """
        Inserta o actualiza una grabación
        
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/06_create_recordings_table.sql
        """
        query = """
        INSERT INTO recordings (
            recording_id, call_id, interaction_id, status, start_time, stop_time, os_login, agent_id
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON DUPLICATE KEY UPDATE
            status = VALUES(status),
            stop_time = VALUES(stop_time)
        """
        
        params = (
            recording.get('recordingId'),
            recording.get('callId'),
            recording.get('interactionId'),
            recording.get('status'),
            recording.get('startTime'),
            recording.get('stopTime'),
            recording.get('osLogin'),
            recording.get('agentId')
        )
        
        return self.execute_insert(query, params)
    
    def insert_event(self, event: Dict) -> int:
        """
        Inserta un evento
        
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/10_create_events_table.sql
        """
        query = """
        INSERT INTO events (
            event_id, event_type, severity, message, interaction_id, call_id, 
            user_id, os_login, timestamp, metadata
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
        """
        
        metadata = json.dumps(event.get('metadata', {})) if event.get('metadata') else None
        
        params = (
            event.get('eventId'),
            event.get('eventType'),
            event.get('severity'),
            event.get('message'),
            event.get('interactionId'),
            event.get('callId'),
            event.get('userId'),
            event.get('osLogin'),
            event.get('timestamp') or datetime.now().isoformat(),
            metadata
        )
        
        return self.execute_insert(query, params)
    
    def insert_api_request(self, endpoint: str, method: str, params: Dict, response: Dict, status_code: int) -> int:
        """
        Inserta un registro de request al API para logging
        
        Args:
            endpoint: Endpoint llamado
            method: Método HTTP
            params: Parámetros de la petición
            response: Respuesta del API
            status_code: Código de estado HTTP
            
        Returns:
            int: ID del registro insertado
            
        NOTA: Los nombres de tabla y columnas son case-sensitive y deben coincidir
        exactamente con los definidos en sql_ddl/12_create_api_requests_table.sql
        """
        query = """
        INSERT INTO api_requests (
            endpoint, method, request_params, response_data, status_code, timestamp
        ) VALUES (
            %s, %s, %s, %s, %s, %s
        )
        """
        
        params_json = json.dumps(params) if params else None
        response_json = json.dumps(response) if response else None
        
        db_params = (
            endpoint,
            method,
            params_json,
            response_json,
            status_code,
            datetime.now().isoformat()
        )
        
        return self.execute_insert(query, db_params)
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.disconnect()

