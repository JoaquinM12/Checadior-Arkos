# Arkos Checador: instalador de Windows

Ejecuta `construir.bat` para crear `dist\Instalador\ArkosChecador-Setup-1.1.9.exe`.
El instalador en español solicita permisos, instala la aplicación y crea el acceso
al menú Inicio. Las versiones nuevas se instalan manualmente ejecutando el nuevo
instalador.

## Requisitos de compilación

- Entorno `venv312` con las dependencias de `requirements.txt`.
- Inno Setup 7, incluido en `tools\InnoPortable` para este proyecto.

## Conexión a MySQL

El instalador crea `%LOCALAPPDATA%\ArkosChecador\conexion_mysql.json` e instala
junto a él el certificado CA. Incluye las credenciales actuales de TiDB solicitadas
para esta instalación. Mantén privado el instalador y el archivo de configuración.
La conexión requiere que TiDB permita la IP pública de la computadora. Si falla, el detalle técnico se guarda en `%LOCALAPPDATA%\\ArkosChecador\\conexion.log`.

La desinstalación conserva la configuración local del usuario.
