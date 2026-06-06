# EcoStock v1 - Sistema de Gestión de Inventario

Sistema de gestión de inventario para productos perecederos con autenticación de usuarios, menú interactivo y control de permisos basado en roles.

## Características Principales

### Sistema de Autenticación

* Login seguro con contraseña hasheada (SHA-256)
* Dos roles de usuario: Administrador y Operador
* Control de acceso basado en permisos

### Gestión de Inventario

* Agregar productos con validación de fecha de vencimiento
* Editar productos (solo administradores)
* Eliminar productos (solo administradores)
* Buscar productos por nombre
* Listar productos con estado de vencimiento

### Alertas y Reportes

* Alertas de vencimiento para productos próximos a vencer
* Reporte de mermas con valor en riesgo
* Dashboard con estadísticas generales
* Persistencia de datos en JSON

### Gestión de Usuarios (Administradores)

* Crear nuevos usuarios
* Listar usuarios del sistema
* Contraseñas seguras con hash SHA-256

### Características Técnicas

* Thread-safe - Soporta hasta 50 usuarios concurrentes
* Pruebas unitarias completas (25+ casos de prueba)
* Persistencia de datos automática
* Interfaz de usuario intuitiva

---

## Cómo Usar

### Instalación

```bash
# No requiere dependencias externas, solo Python 3.9+
python ecostockV1_mejorado.py
```

### Usuarios de Prueba

| Usuario        | Contraseña  | Rol           |
| -------------- | ----------- | ------------- |
| Ana Admin      | admin123    | Administrador |
| Pedro Operador | operador123 | Operador      |

### Menú Principal

```text
MENU PRINCIPAL

1. Ver Dashboard           # Estadísticas generales
2. Listar Productos        # Todos los productos
3. Buscar Producto         # Búsqueda por nombre
4. Agregar Producto        # Nuevo producto
5. Editar Producto         # Solo Admin
6. Eliminar Producto       # Solo Admin
7. Gestionar Usuarios      # Solo Admin
8. Ver Alertas             # Próximos a vencer
9. Reporte de Mermas       # Análisis de riesgo
0. Cerrar Sesión
```

---

## Requerimientos Implementados

### R01 - Validación de Fechas de Vencimiento

* Rechaza fechas anteriores a la fecha actual
* Valida en ingreso y edición de productos
* Casos de prueba: fecha futura, pasada, hoy, ayer

### R02 - Cálculo de Valor Total de Stock

* Fórmula: `(Precio Unitario × Cantidad) - Descuento`
* Soporta valores negativos (merma)
* Casos de prueba: con/sin descuento, descuento mayor, precio cero

### R03 - Concurrencia (50 usuarios)

* Thread-safe con locks (mutex)
* IDs únicos garantizados
* Casos de prueba: 50 hilos simultáneos

### R04 - Control de Acceso

* Solo Administradores pueden eliminar
* Solo Administradores pueden editar
* Solo Administradores pueden crear usuarios
* Excepciones específicas: `PermisoDenegadoError`

---

## Pruebas Unitarias

Ejecutar todas las pruebas:

```bash
python test_ecostock.py
```

### Cobertura de Pruebas

* TestR01FechaVencimiento - 4 casos
* TestR02ValorTotalStock - 4 casos
* TestR03Concurrencia - 2 casos
* TestR04ControlAcceso - 3 casos
* TestAlertasYReportes - 2 casos
* TestAutenticacion - 4 casos
* TestEdicionProductos - 3 casos
* TestBusquedaProductos - 4 casos
* TestDashboard - 1 caso

**Total: 27 casos de prueba**

---

## Estructura de Archivos

```text
ecostock v.1/
├── ecostockV1_mejorado.py      # Aplicación principal
├── test_ecostock.py            # Suite de pruebas
├── datos_ecostock.json         # Persistencia (auto-generado)
├── README.md                   # Esta documentación
└── ecostockV1.py               # Archivo original (legacy)
```

---

## Flujo de la Aplicación

```text
INICIO
│
├─ LOGIN
│   ├─ Solicita usuario y contraseña
│   ├─ Valida contra base de usuarios
│   └─ Carga sesión
│
├─ MENU PRINCIPAL
│   ├─ Ver Dashboard
│   ├─ Gestionar Inventario
│   │  ├─ Listar
│   │  ├─ Buscar
│   │  ├─ Agregar
│   │  ├─ Editar (Admin)
│   │  └─ Eliminar (Admin)
│   ├─ Ver Alertas
│   ├─ Reportes
│   └─ Gestión Usuarios (Admin)
│
└─ SALIDA
    └─ Guarda datos automáticamente
```

---

## Seguridad

* Contraseñas hasheadas con SHA-256 (no reversible)
* Control de acceso basado en roles (RBAC)
* Thread-safety mediante locks en operaciones de escritura
* Validación de entrada para tipos de datos y rangos

---

## Mejoras Futuras

* [ ] Base de datos SQL (SQLite/PostgreSQL)
* [ ] API REST con FastAPI/Flask
* [ ] Autenticación con JWT
* [ ] Interfaz web/móvil
* [ ] Reportes en PDF/Excel
* [ ] Estadísticas avanzadas
* [ ] Historial de cambios (auditoría)
* [ ] Backup automático en la nube

---

## Notas para Desarrolladores

### Cómo Agregar un Nuevo Menú

```python
# En la clase InterfazUsuario
elif opcion == 'X':
    self.nuevo_menu()

def nuevo_menu(self):
    self.limpiar_pantalla()
    self.mostrar_titulo("Título del Menú")
    # Tu código aquí
    self.pausa()
```

### Cómo Agregar una Nueva Funcionalidad

```python
# En la clase SistemaInventario
def nueva_funcionalidad(self):
    with self._lock:
        # Código thread-safe
        pass
```

### Ejecutar una Prueba Específica

```bash
python -m unittest test_ecostock.TestR01FechaVencimiento -v
```

---

## Autor

Mejoras desarrolladas con Claude 3.5 Sonnet (Copilot CLI)

**Caso de Estudio:** Calidad de Componentes Software
**Docente:** Juan Pablo Contreras Bustos

---

## Soporte

Para reportar errores o sugerencias:

1. Revisa la sección de Mejoras Futuras.
2. Verifica que el error no esté cubierto por las pruebas.
3. Detalla el paso a paso para reproducir el problema.

---

**Última actualización:** 2026-06-06
**Versión:** 1.0
**Estado:** Producción
