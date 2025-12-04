# DDL Scripts para SingleStore - ConnectAPI

Este directorio contiene los scripts DDL para crear la estructura de base de datos en SingleStore.

## IMPORTANTE: Características de SingleStore

### Case-Sensitive

**SingleStore es case-sensitive**. Todos los nombres de:
- Bases de datos
- Tablas
- Columnas
- Índices

Deben coincidir **exactamente** (incluyendo mayúsculas/minúsculas) entre:
- Los DDLs en este directorio
- Las queries SQL en el código Python (`connectapi_module/singlestore_db.py`)
- La configuración de la base de datos

**Ejemplo**: Si en el DDL se define `interactions` (minúsculas), NO usar `Interactions` o `INTERACTIONS` en las queries.

### Tipo de Tabla: COLUMNSTORE

**Todas las tablas son COLUMNSTORE** (almacenadas en disco, optimizadas para análisis):
- Por defecto, SingleStore crea tablas COLUMNSTORE, no es necesario especificarlo explícitamente
- Se usa `CREATE TABLE` (sin especificar COLUMNSTORE, es el default)
- Optimizadas para consultas analíticas y grandes volúmenes de datos
- Los datos se almacenan en formato columnar para mejor compresión y rendimiento
- No son tablas en memoria, se almacenan en disco de forma persistente

### REFERENCE TABLES vs SHARDED TABLES

**REFERENCE TABLES** (para tablas pequeñas):
- Tablas pequeñas (users, groups, profiles) usan `CREATE REFERENCE TABLE`
- Se replican en todos los nodos del cluster
- No necesitan shard key
- Permiten UNIQUE keys sin restricciones de shard key

**SHARDED TABLES** (para tablas grandes):
- Tablas grandes (interactions, recordings, events, etc.) usan `CREATE TABLE`
- Se distribuyen entre nodos usando shard key (automáticamente el PRIMARY KEY)
- Las UNIQUE keys deben incluir todas las columnas del shard key
- Solución: Usar la columna única como PRIMARY KEY directamente (no id autoincremental + UNIQUE)

### Restricciones de Índices

**SingleStore NO soporta múltiples índices HASH en las mismas columnas**:
- Las columnas con `PRIMARY KEY` ya crean un índice HASH implícito
- Las columnas con `UNIQUE` ya crean un índice HASH implícito
- **NO crear índices adicionales (`KEY`) en columnas que ya tienen PRIMARY KEY o UNIQUE**
- Ejemplo: Si tienes `os_login VARCHAR(255) NOT NULL UNIQUE`, NO crear `KEY (os_login)` adicional
- Ejemplo: Si tienes `PRIMARY KEY (interaction_id, business_data_key)`, NO crear `KEY (business_data_key)` adicional
- Los índices en otras columnas (que no son PRIMARY KEY ni UNIQUE) están permitidos y son recomendados para JOINs y filtros

### Restricciones de UNIQUE Keys con SHARD KEY

**Las UNIQUE keys deben incluir todas las columnas del SHARD KEY**:
- El SHARD KEY se crea automáticamente usando el PRIMARY KEY
- Si tienes `PRIMARY KEY (id)` y `UNIQUE KEY (user_id)`, causará error
- Solución 1: Para tablas pequeñas, usar `CREATE REFERENCE TABLE` (replicada, no necesita shard key)
- Solución 2: Para tablas grandes, usar la columna única como PRIMARY KEY directamente
  - En lugar de: `id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id VARCHAR(255) UNIQUE`
  - Usar: `user_id VARCHAR(255) PRIMARY KEY`

### Foreign Keys

**SingleStore NO soporta la ejecución de FOREIGN KEY constraints**:
- Aunque puedes definir foreign keys en el esquema, SingleStore NO las ejecuta
- Las relaciones son lógicas y deben manejarse a nivel de aplicación
- Los índices se mantienen para mejorar el rendimiento de JOINs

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

### Relaciones Lógicas

**IMPORTANTE: SingleStore NO soporta la ejecución de FOREIGN KEY constraints.**

Las relaciones entre tablas son **lógicas** y deben manejarse a nivel de aplicación:

- `interactions` se relaciona con `users` mediante `user_id` y `os_login` (relaciones lógicas)
- `recordings`, `compliance_recordings`, `playback_sessions`, `archives`, `events`, `business_data` se relacionan con `interactions` mediante `interaction_id` (relaciones lógicas)
- `events` también se relaciona con `users` mediante `user_id` (relación lógica)

Los índices se mantienen para mejorar el rendimiento de las consultas JOIN, pero la integridad referencial debe manejarse en el código de la aplicación.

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

## Documentación y Comentarios

**Todas las tablas y columnas tienen documentación completa** para uso con AI y herramientas de análisis:

- **Comentarios a nivel de tabla**: Cada tabla tiene un `COMMENT = '...'` que describe su propósito y relaciones lógicas
- **Comentarios a nivel de columna**: Cada columna tiene un `COMMENT '...'` que describe su propósito, formato y relaciones
- **Comentarios en índices**: Cada índice tiene un `COMMENT '...'` que explica su propósito de optimización

Esta documentación permite a herramientas de AI y análisis entender la estructura y propósito de cada elemento sin necesidad de consultar código externo.

## Notas Importantes

- **SingleStore NO soporta FOREIGN KEY constraints**: Aunque puedes definir foreign keys en el esquema, SingleStore NO las ejecuta. Las relaciones son lógicas y deben manejarse a nivel de aplicación.
- **Sintaxis correcta**: 
  - Tablas pequeñas (users, groups, profiles): `CREATE REFERENCE TABLE` (replicada, no necesita shard key)
  - Tablas grandes (interactions, recordings, events, etc.): `CREATE TABLE` (COLUMNSTORE es el default, no es necesario especificarlo)
- Todas las tablas usan `utf8mb4` para soportar caracteres Unicode completos
- Los índices están optimizados para las consultas más comunes (JOINs, filtros, etc.)
- La tabla `interactions` es la tabla central que relaciona lógicamente con todas las demás
- **Case-sensitive**: SingleStore es case-sensitive. Todos los nombres de tablas y columnas deben coincidir exactamente.
- **Integridad referencial**: Debe implementarse en el código de la aplicación (por ejemplo, en `connectapi_module/singlestore_db.py`)

