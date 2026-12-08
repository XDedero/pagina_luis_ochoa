# Guía para conectar el proyecto con Supabase y envío de correos

## 1. Crear proyecto en Supabase
1. Entra a [supabase.com](https://supabase.com/) y crea un nuevo proyecto.
2. En **Project Settings → Database**, copia la **Connection string (URI)** (se recomienda el *Transaction Pooler* o *Session Pooler* en formato `postgresql://postgres.[REF]:[PASSWORD]@...`).
3. En **Project Settings → API**, copia:
   - **Project URL** (`SUPABASE_URL`)
   - **service_role secret** (`SUPABASE_SERVICE_ROLE_KEY`)

## 2. Configurar el archivo `.env`
En la raíz del proyecto (`proyecto_pagina/`), edita el archivo `.env` (basado en `.env.example`) y pega tus credenciales:

```env
SECRET_KEY=...
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost

DATABASE_URL=postgresql://postgres.[TU-REF]:[TU-PASSWORD]@aws-0-[REGION].pooler.supabase.com:6543/postgres
SUPABASE_URL=https://[TU-REF].supabase.co
SUPABASE_SERVICE_ROLE_KEY=eyJ...
SUPABASE_BUCKET=imagenes

EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=tu_correo@gmail.com
EMAIL_HOST_PASSWORD=tu_clave_de_aplicacion
DEFAULT_FROM_EMAIL=SACMIN SpA <tu_correo@gmail.com>
```

> **Nota para Gmail:** debes activar la verificación en dos pasos en tu cuenta Google y generar una **Contraseña de aplicación** (no uses tu contraseña normal de Gmail).

## 3. Subir tablas e imágenes existentes a Supabase
Una vez completado `.env`, ejecuta:

```powershell
python manage.py subir_a_supabase --migrar-sqlite
```

Este comando realiza automáticamente:
1. Crea o verifica el bucket público `imagenes` en **Supabase Storage**.
2. Ejecuta las migraciones creando todas las tablas en **Supabase PostgreSQL**.
3. Transfiere los textos, servicios, proyectos, carruseles, cuentas y sube las imágenes locales (optimizadas en formato WebP liviano) a **Supabase Storage**.

Si vas a iniciar con una base de datos limpia (sin migrar `db.sqlite3`), ejecuta:

```powershell
python manage.py subir_a_supabase
python manage.py inicializar_administrador --correo tu_correo@empresa.cl
```

## 4. Producción (al subir a un hosting web)
En tu servidor de producción configura las mismas variables de entorno con:
- `DEBUG=False`
- `ALLOWED_HOSTS=tudominio.com,www.tudominio.com`
- `CSRF_TRUSTED_ORIGINS=https://tudominio.com,https://www.tudominio.com`
- Ejecuta `python manage.py collectstatic --noinput` antes de iniciar el servidor.
