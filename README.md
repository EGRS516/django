# E-Commerce Django API

Este repositorio contiene la API del e-commerce construida con Django y Django REST Framework. 
El proyecto está configurado y optimizado para ser desplegado en un entorno de producción (ya sea un Hosting Compartido con cPanel, un VPS, o plataformas como Railway/Render).

---

## 🚀 Requisitos Previos (Para despliegue)

1. Python 3.9+ 
2. PostgreSQL (Recomendado) o MySQL/SQLite según la plataforma.
3. El servidor debe soportar variables de entorno (o soportar un archivo `.env`).

---

## 📦 Guía de Despliegue en Producción

El proyecto ya cuenta con las siguientes adaptaciones para producción:
- **Variables de entorno:** Usa `django-environ` para separar credenciales del código fuente.
- **Archivos Estáticos:** Se configuró `WhiteNoise` y `STATIC_ROOT` para servir estáticos eficientemente sin depender estrictamente de Nginx/Apache.
- **Archivos Multimedia:** Se configuraron las rutas `MEDIA_URL` y `MEDIA_ROOT` para alojar imágenes de productos y uploads de usuarios.

### 1. Variables de Entorno

En el servidor de producción, debes crear un archivo `.env` en la misma carpeta donde se encuentra tu archivo `manage.py` o configurarlo directamente en el panel de despliegue.

Un ejemplo del archivo `.env` en producción sería:
```ini
# IMPORTANTE: En producción esto SIEMPRE debe ser False
DEBUG=False

# Genera una llave nueva y secreta
SECRET_KEY=tu_clave_secreta_aqui_no_la_compartas

# Agrega los dominios de tu servidor (ej. misitio.com)
ALLOWED_HOSTS=midominio.com,www.midominio.com,127.0.0.1

# Los orígenes CORS para tu Frontend (React, Vue, etc)
CORS_ALLOWED_ORIGINS=https://midominio-frontend.com

# URL de la base de datos (Ejemplo para Postgres)
DATABASE_URL=postgres://usuario:contrasena@localhost:5432/nombre_base_de_datos
```

### 2. Pasos para instalar en el Servidor (Consola)

Una vez hayas clonado el código o subido por FTP a tu servidor, ejecuta los siguientes pasos mediante terminal en la raíz del proyecto:

```bash
# 1. Crea y activa tu entorno virtual
python3 -m venv venv
source venv/bin/activate

# 2. Instala las dependencias
pip install -r requirements.txt

# 3. Corre las migraciones a la Base de Datos
python manage.py migrate

# 4. Recolecta los archivos estáticos (Para WhiteNoise / Servidor Web)
python manage.py collectstatic --noinput

# 5. Crea el super usuario administrador (Opcional pero recomendado para entrar al Panel)
python manage.py createsuperuser
```

### 3. Configurando el Servidor Web

#### Opción A: Hosting Compartido (cPanel / Phusion Passenger)
En la mayoría de Hostings tipo cPanel, usarás la opción "Setup Python App". 
Cuando crees la aplicación, el cPanel generará un archivo autogenerado llamado `passenger_wsgi.py`. 
Para conectar esta app de Django, debes editar ese archivo `passenger_wsgi.py` en tu servidor y reemplazar todo su contenido por:
```python
from ecommerce.wsgi import application
```

#### Opción B: VPS (Gunicorn + Nginx)
Si estás en un VPS de DigitalOcean / AWS / Linode, usa el Gunicorn que ya viene incluido en `requirements.txt`.
Para probarlo:
```bash
gunicorn ecommerce.wsgi:application --bind 0.0.0.0:8000
```
Para producción deberás crear un servicio de Systemd para Gunicorn y configurar Nginx como proxy reverso hacia ese socket además de servir directamente la carpeta `/media/` (y `/staticfiles/` pero WhiteNoise puede hacerse cargo de estos).

---

## 🛠 Entorno de Desarrollo Local

Si necesitas trabajar en la aplicación localmente, estos son los pasos:

1. Crea entorno virtual: `python -m venv venv`
2. Activa entorno: `source venv/bin/activate` (o `venv\Scripts\activate` en Windows)
3. Instala requerimientos: `pip install -r requirements.txt`
4. Crea archivo `.env` en la raíz (usa como base las variables de arriba pero con `DEBUG=True`).
5. Corre la base de datos (con Docker o local). Si usas Docker Compose, incluye el archivo `docker-compose.yml`.
6. Migra: `python manage.py migrate`
7. Corre el servidor: `python manage.py runserver`

## 🤝 Autor / Traspaso
Este proyecto está preparado y estructurado listamente para empaquetarse. Revisa la documentación de Django REST Framework ante cualquier duda de enrutamiento o esquemas de la API.
