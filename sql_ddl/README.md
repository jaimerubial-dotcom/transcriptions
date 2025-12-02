# DDL Scripts para SingleStore - ConnectAPI

Este directorio contiene los scripts DDL para crear la estructura de base de datos en SingleStore.

## IMPORTANTE: Case-Sensitive

**SingleStore es case-sensitive**. Todos los nombres de:
- Bases de datos
- Tablas
- Columnas
- Índices
- Foreign keys

Deben coincidir **exactamente** (incluyendo mayúsculas/minúsculas) entre:
- Los DDLs en este directorio
- Las queries SQL en el código Python (`connectapi_module/singlestore_db.py`)
- La configuración de la base de datos

**Ejemplo**: Si en el DDL se define `interactions` (minúsculas), NO usar `Interactions` o `INTERACTIONS` en las queries.

## Estructura de Tablas

Las tablas están diseñadas de forma relacional para permitir consultas eficientes con un ID único:

### Tablas Principales

1. **users** - Usuarios del sistema
2. **interactions** - Tabla central con todas las interacciones/llamadas
3. **groups** - Grupos de usuarios
4. **profiles** - Perfiles de usuarios
5. **recordings** - Grabaciones de llamadas
6. **compliance_recordings** - Grabaciones de compliance
7. **playback_sessions** - Sesiones de reproducción
8. **archives** - Archivos archivados
9. **events** - Eventos del sistema
10. **business_data** - Datos de negocio relacionados con interacciones
11. **api_requests** - Logging de requests al API

### Relaciones

- `interactions` tiene foreign keys a `users` (user_id, os_login)
- `recordings`, `compliance_recordings`, `playback_sessions`, `archives`, `events`, `business_data` tienen foreign keys a `interactions` (interaction_id)
- `events` también tiene foreign key a `users` (user_id)

## Instalación

### Opción 1: Script completo (recomendado)

```bash
mysql -h <host> -P <port> -u <user> -p < sql_ddl/00_all_tables.sql
```

### Opción 2: Scripts individuales

Ejecutar en orden:

1. `01_create_database.sql` - Crear base de datos
2. `03_create_users_table.sql` - Crear tabla de usuarios (primero por foreign keys)
3. `02_create_interactions_table.sql` - Crear tabla de interacciones
4. `04_create_groups_table.sql` - Crear tabla de grupos
5. `05_create_profiles_table.sql` - Crear tabla de perfiles
6. `06_create_recordings_table.sql` - Crear tabla de grabaciones
7. `07_create_compliance_recordings_table.sql` - Crear tabla de compliance
8. `08_create_playback_sessions_table.sql` - Crear tabla de playback
9. `09_create_archives_table.sql` - Crear tabla de archivos
10. `10_create_events_table.sql` - Crear tabla de eventos
11. `11_create_business_data_table.sql` - Crear tabla de business data
12. `12_create_api_requests_table.sql` - Crear tabla de logging

## Notas

- Todas las tablas usan `utf8mb4` para soportar caracteres Unicode completos
- Los índices están optimizados para las consultas más comunes
- Las foreign keys están configuradas con `ON DELETE CASCADE` o `ON DELETE SET NULL` según corresponda
- La tabla `interactions` es la tabla central que relaciona con todas las demás
