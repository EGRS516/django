# E-Commerce Django API 🚀

Este proyecto es una API REST robusta para una plataforma de comercio electrónico, construida con **Django** y **Django REST Framework**. Incluye gestión de catálogo, inventario atómico, pedidos y usuarios personalizados con roles.

El proyecto está optimizado para entornos de producción y cuenta con una configuración completa de Docker para desarrollo y despliegue.

---

## 🛠 Tecnologías Utilizadas

- **Backend:** Django 4.2+ & Django REST Framework
- **Base de Datos:** PostgreSQL 15 (con Full Text Search)
- **Autenticación:** JWT (SimpleJWT)
- **Documentación:** Swagger / OpenAPI (drf-spectacular)
- **Servidor:** Gunicorn & WhiteNoise (para estáticos)
- **Contenedores:** Docker & Docker Compose

---

## 📦 Requisitos Previos

- [Docker](https://www.docker.com/) y [Docker Compose](https://docs.docker.com/compose/) instalados.
- (Opcional) Python 3.12 si deseas ejecutarlo fuera de Docker.

---

## 🚀 Inicio Rápido (Con Docker)

La forma más rápida de levantar el proyecto es usando Docker:

1. **Configurar el entorno:**
   Copia el archivo de ejemplo y ajusta las variables si es necesario:
   ```bash
   cp .env.example .env
   ```

2. **Levantar los servicios:**
   ```bash
   docker compose up --build
   ```

Este comando:
- Construirá la imagen de Django.
- Levantará una base de datos PostgreSQL.
- Ejecutará automáticamente las migraciones.
- Recolectará los archivos estáticos.
- Iniciará el servidor Gunicorn en el puerto `8000`.

---

## ⚙️ Comandos Útiles (Makefile)

Hemos incluido un `Makefile` para facilitar las tareas comunes:

- `make up`: Levanta los contenedores en segundo plano.
- `make down`: Detiene y elimina los contenedores.
- `make build`: Reconstruye las imágenes.
- `make migrate`: Ejecuta las migraciones pendientes.
- `make createsuperuser`: Crea un usuario administrador.
- `make shell`: Abre una consola interactiva de Django.
- `make test`: Ejecuta la suite de pruebas.
- `make logs`: Muestra los logs del servicio web.

---

## 📖 Documentación de la API

Una vez que el servidor esté corriendo, puedes acceder a la documentación interactiva en:

- **Swagger UI:** `http://localhost:8000/api/docs/`
- **Redoc:** `http://localhost:8000/api/redoc/`
- **Esquema OpenAPI:** `http://localhost:8000/api/schema/`

---

## 🔒 Usuarios y Roles

El sistema utiliza un modelo de usuario personalizado con los siguientes roles:
- **ADMIN:** Acceso total al panel y API.
- **MANAGER:** Gestión de catálogo y visualización de todos los pedidos.
- **CUSTOMER:** Usuario final que puede ver productos y gestionar sus propios pedidos.

---

## 🏗 Estructura del Proyecto

- `catalog/`: Gestión de categorías y productos (con búsqueda avanzada).
- `inventory/`: Control de stock atómico para evitar errores de inventario en compras concurrentes.
- `orders/`: Procesamiento de pedidos y aplicación de cupones.
- `users/`: Modelo de usuario personalizado y permisos.
- `ecommerce/`: Configuración central del proyecto.

---

## 🌐 Despliegue en Producción

El proyecto ya incluye:
- **WhiteNoise:** Para servir archivos estáticos de forma eficiente.
- **Seguridad:** Configuraciones de SSL/HSTS preparadas (activar `DEBUG=False`).
- **Gunicorn:** Servidor WSGI de alto rendimiento.
- **Signals:** Automatización de procesos internos (como la creación de stock).
