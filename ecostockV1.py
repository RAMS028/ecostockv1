from datetime import date, datetime, timedelta
from dataclasses import dataclass, field, asdict
from typing import Optional
import threading
import json
import os
import hashlib
from pathlib import Path

@dataclass
class Producto:
    id: int
    nombre: str
    precio_unitario: float
    cantidad: int
    descuento_aplicable: float
    fecha_vencimiento: date

    def valor_total_stock(self) -> float:
        return (self.precio_unitario * self.cantidad) - self.descuento_aplicable

    def dias_para_vencer(self) -> int:
        return (self.fecha_vencimiento - date.today()).days

    def esta_por_vencer(self, umbral_dias: int = 7) -> bool:
        return 0 <= self.dias_para_vencer() <= umbral_dias

    def esta_vencido(self) -> bool:
        return self.dias_para_vencer() < 0


@dataclass
class Usuario:
    id: int
    nombre: str
    perfil: str
    contraseña_hash: str = field(default="")

    def es_administrador(self) -> bool:
        return self.perfil == "Administrador"

    def verificar_contraseña(self, contraseña: str) -> bool:
        return hashlib.sha256(contraseña.encode()).hexdigest() == self.contraseña_hash


class FechaVencimientoInvalidaError(Exception):
    pass

class PermisoDenegadoError(Exception):
    pass

class ProductoNoEncontradoError(Exception):
    pass

class UsuarioNoEncontradoError(Exception):
    pass

class ErrorAutenticacion(Exception):
    pass


class SistemaInventario:
    def __init__(self):
        self._productos: dict[int, Producto] = {}
        self._usuarios: dict[int, Usuario] = {}
        self._lock = threading.Lock()
        self._siguiente_id = 1
        self._siguiente_id_usuario = 1
        self._archivo_datos = "datos_ecostock.json"
        self._inicializar_usuarios_defecto()

    def _inicializar_usuarios_defecto(self):
        if not self._usuarios:
            admin = Usuario(
                id=1,
                nombre="Ana Admin",
                perfil="Administrador",
                contraseña_hash=hashlib.sha256("admin123".encode()).hexdigest()
            )
            operador = Usuario(
                id=2,
                nombre="Pedro Operador",
                perfil="Operador",
                contraseña_hash=hashlib.sha256("operador123".encode()).hexdigest()
            )
            self._usuarios[1] = admin
            self._usuarios[2] = operador
            self._siguiente_id_usuario = 3

    def autenticar_usuario(self, nombre: str, contraseña: str) -> Usuario:
        for usuario in self._usuarios.values():
            if usuario.nombre == nombre and usuario.verificar_contraseña(contraseña):
                return usuario
        raise ErrorAutenticacion(f"Credenciales inválidas para usuario '{nombre}'.")

    def listar_usuarios(self) -> list[Usuario]:
        return list(self._usuarios.values())

    def crear_usuario(self, nombre: str, perfil: str, contraseña: str, usuario_actual: Usuario) -> Usuario:
        if not usuario_actual.es_administrador():
            raise PermisoDenegadoError("Solo administradores pueden crear usuarios.")
        
        with self._lock:
            usuario = Usuario(
                id=self._siguiente_id_usuario,
                nombre=nombre,
                perfil=perfil,
                contraseña_hash=hashlib.sha256(contraseña.encode()).hexdigest()
            )
            self._usuarios[self._siguiente_id_usuario] = usuario
            self._siguiente_id_usuario += 1
        return usuario

    def ingresar_producto(
        self,
        nombre: str,
        precio_unitario: float,
        cantidad: int,
        descuento_aplicable: float,
        fecha_vencimiento: date,
    ) -> Producto:
        if fecha_vencimiento < date.today():
            raise FechaVencimientoInvalidaError(
                f"La fecha {fecha_vencimiento} es anterior a hoy ({date.today()})."
            )
        if precio_unitario < 0:
            raise ValueError("El precio unitario no puede ser negativo.")
        if cantidad < 0:
            raise ValueError("La cantidad no puede ser negativa.")
        if descuento_aplicable < 0:
            raise ValueError("El descuento no puede ser negativo.")

        with self._lock:
            producto = Producto(
                id=self._siguiente_id,
                nombre=nombre,
                precio_unitario=precio_unitario,
                cantidad=cantidad,
                descuento_aplicable=descuento_aplicable,
                fecha_vencimiento=fecha_vencimiento,
            )
            self._productos[self._siguiente_id] = producto
            self._siguiente_id += 1
        return producto

    def eliminar_producto(self, id_producto: int, usuario: Usuario) -> None:
        if not usuario.es_administrador():
            raise PermisoDenegadoError(
                f"El usuario '{usuario.nombre}' (perfil: {usuario.perfil}) "
                "no tiene permisos para eliminar productos."
            )
        with self._lock:
            if id_producto not in self._productos:
                raise ProductoNoEncontradoError(
                    f"No existe un producto con id={id_producto}."
                )
            del self._productos[id_producto]

    def editar_producto(self, id_producto: int, usuario: Usuario, **kwargs) -> Producto:
        if not usuario.es_administrador():
            raise PermisoDenegadoError(
                f"El usuario '{usuario.nombre}' no tiene permisos para editar productos."
            )
        with self._lock:
            if id_producto not in self._productos:
                raise ProductoNoEncontradoError(f"Producto id={id_producto} no encontrado.")
            
            producto = self._productos[id_producto]
            for key, value in kwargs.items():
                if hasattr(producto, key) and key != 'id':
                    if key == 'fecha_vencimiento' and isinstance(value, str):
                        value = date.fromisoformat(value)
                    if key == 'fecha_vencimiento' and value < date.today():
                        raise FechaVencimientoInvalidaError(
                            f"La fecha {value} es anterior a hoy ({date.today()})."
                        )
                    setattr(producto, key, value)
            return producto

    def alertas_por_vencer(self, umbral_dias: int = 7) -> list[Producto]:
        with self._lock:
            return [p for p in self._productos.values() if p.esta_por_vencer(umbral_dias)]

    def reporte_mermas(self) -> dict:
        with self._lock:
            vencidos = [p for p in self._productos.values() if p.esta_vencido()]
            por_vencer = [p for p in self._productos.values() if p.esta_por_vencer()]

        valor_en_riesgo = sum(p.valor_total_stock() for p in vencidos + por_vencer)

        return {
            "vencidos": vencidos,
            "por_vencer_7_dias": por_vencer,
            "valor_total_en_riesgo": round(valor_en_riesgo, 2),
        }

    def dashboard(self) -> dict:
        with self._lock:
            productos = list(self._productos.values())
            total_productos = len(productos)
            valor_total = sum(p.valor_total_stock() for p in productos)
            cantidad_total = sum(p.cantidad for p in productos)
            vencidos = len([p for p in productos if p.esta_vencido()])
            por_vencer = len([p for p in productos if p.esta_por_vencer()])

        return {
            "total_productos": total_productos,
            "valor_total_stock": round(valor_total, 2),
            "cantidad_total_unidades": cantidad_total,
            "productos_vencidos": vencidos,
            "productos_por_vencer": por_vencer,
            "fecha_reporte": date.today().isoformat(),
        }

    def obtener_producto(self, id_producto: int) -> Producto:
        with self._lock:
            if id_producto not in self._productos:
                raise ProductoNoEncontradoError(f"Producto id={id_producto} no encontrado.")
            return self._productos[id_producto]

    def listar_productos(self) -> list[Producto]:
        with self._lock:
            return list(self._productos.values())

    def buscar_productos(self, nombre: str) -> list[Producto]:
        with self._lock:
            return [p for p in self._productos.values() if nombre.lower() in p.nombre.lower()]

    def guardar_datos(self) -> None:
        datos = {
            "productos": [
                {
                    **asdict(p),
                    "fecha_vencimiento": p.fecha_vencimiento.isoformat()
                }
                for p in self._productos.values()
            ],
            "siguiente_id": self._siguiente_id,
        }
        with open(self._archivo_datos, 'w', encoding='utf-8') as f:
            json.dump(datos, f, indent=2, ensure_ascii=False)

    def cargar_datos(self) -> None:
        if os.path.exists(self._archivo_datos):
            with open(self._archivo_datos, 'r', encoding='utf-8') as f:
                datos = json.load(f)
                self._siguiente_id = datos.get("siguiente_id", 1)
                for p_data in datos.get("productos", []):
                    p_data["fecha_vencimiento"] = date.fromisoformat(p_data["fecha_vencimiento"])
                    producto = Producto(**p_data)
                    self._productos[producto.id] = producto


class InterfazUsuario:
    def __init__(self):
        self.sistema = SistemaInventario()
        self.usuario_actual: Optional[Usuario] = None

    def limpiar_pantalla(self):
        os.system('cls' if os.name == 'nt' else 'clear')

    def mostrar_titulo(self, titulo: str):
        print("\n" + "=" * 60)
        print(f"  {titulo}")
        print("=" * 60)

    def pausa(self):
        input("\nPresiona ENTER para continuar...")

    def login(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("🔐 SISTEMA DE LOGIN - ECOSTOCK v2.0")
        
        print("\n┌─ Usuarios de prueba:")
        print("│  Admin:    usuario='Ana Admin', contraseña='admin123'")
        print("│  Operador: usuario='Pedro Operador', contraseña='operador123'")
        print("└─")
        
        while True:
            try:
                nombre = input("\nNombre de usuario (o 'salir'): ").strip()
                if nombre.lower() == 'salir':
                    print("¡Hasta luego!")
                    exit()
                
                contraseña = input("Contraseña: ").strip()
                self.usuario_actual = self.sistema.autenticar_usuario(nombre, contraseña)
                print(f"\n✓ ¡Bienvenido {self.usuario_actual.nombre}!")
                self.pausa()
                return
            except ErrorAutenticacion as e:
                print(f"\n✗ {e}")

    def menu_principal(self):
        while True:
            self.limpiar_pantalla()
            self.mostrar_titulo(f"📦 MENU PRINCIPAL - {self.usuario_actual.nombre} ({self.usuario_actual.perfil})")
            
            print("\n┌─ OPCIONES:")
            print("│  1. Ver Dashboard")
            print("│  2. Listar Productos")
            print("│  3. Buscar Producto")
            print("│  4. Agregar Producto")
            
            if self.usuario_actual.es_administrador():
                print("│  5. Editar Producto")
                print("│  6. Eliminar Producto")
                print("│  7. Gestionar Usuarios")
            
            print("│  8. Ver Alertas de Vencimiento")
            print("│  9. Reporte de Mermas")
            print("│  0. Cerrar Sesión")
            print("└─")
            
            opcion = input("\nElige una opción: ").strip()
            
            try:
                if opcion == '1':
                    self.ver_dashboard()
                elif opcion == '2':
                    self.listar_productos()
                elif opcion == '3':
                    self.buscar_producto()
                elif opcion == '4':
                    self.agregar_producto()
                elif opcion == '5' and self.usuario_actual.es_administrador():
                    self.editar_producto()
                elif opcion == '6' and self.usuario_actual.es_administrador():
                    self.eliminar_producto()
                elif opcion == '7' and self.usuario_actual.es_administrador():
                    self.gestionar_usuarios()
                elif opcion == '8':
                    self.ver_alertas()
                elif opcion == '9':
                    self.reporte_mermas()
                elif opcion == '0':
                    print("\n¡Hasta luego!")
                    self.sistema.guardar_datos()
                    exit()
                else:
                    print("✗ Opción no válida")
                    self.pausa()
            except Exception as e:
                print(f"\n✗ Error: {e}")
                self.pausa()

    def ver_dashboard(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("📊 DASHBOARD")
        
        dashboard = self.sistema.dashboard()
        print(f"\n📈 Estadísticas Generales:")
        print(f"   Total de Productos: {dashboard['total_productos']}")
        print(f"   Valor Total Stock: ${dashboard['valor_total_stock']:,.2f}")
        print(f"   Unidades Totales: {dashboard['cantidad_total_unidades']}")
        print(f"   Productos Vencidos: {dashboard['productos_vencidos']}")
        print(f"   Productos por Vencer: {dashboard['productos_por_vencer']}")
        print(f"   Fecha: {dashboard['fecha_reporte']}")
        
        self.pausa()

    def listar_productos(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("📋 INVENTARIO DE PRODUCTOS")
        
        productos = self.sistema.listar_productos()
        if not productos:
            print("\n✗ No hay productos registrados.")
        else:
            print(f"\n{'ID':<5} {'Nombre':<20} {'Precio':<10} {'Cantidad':<10} {'Vencimiento':<15} {'Valor Stock':<15}")
            print("-" * 75)
            for p in productos:
                estado = "🔴 VENCIDO" if p.esta_vencido() else "🟡 PRÓXIMO" if p.esta_por_vencer() else "🟢"
                print(f"{p.id:<5} {p.nombre:<20} ${p.precio_unitario:<9.2f} {p.cantidad:<10} {p.fecha_vencimiento} {estado:<10} ${p.valor_total_stock():<14.2f}")
        
        self.pausa()

    def buscar_producto(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("🔍 BUSCAR PRODUCTO")
        
        nombre = input("\nIngresa el nombre del producto a buscar: ").strip()
        productos = self.sistema.buscar_productos(nombre)
        
        if not productos:
            print(f"\n✗ No se encontraron productos con '{nombre}'.")
        else:
            print(f"\n✓ Se encontraron {len(productos)} resultado(s):\n")
            for p in productos:
                print(f"   ID: {p.id}")
                print(f"   Nombre: {p.nombre}")
                print(f"   Precio: ${p.precio_unitario}")
                print(f"   Cantidad: {p.cantidad}")
                print(f"   Descuento: ${p.descuento_aplicable}")
                print(f"   Vencimiento: {p.fecha_vencimiento}")
                print(f"   Valor Total: ${p.valor_total_stock():.2f}")
                print(f"   Días para vencer: {p.dias_para_vencer()}")
                print()
        
        self.pausa()

    def agregar_producto(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("➕ AGREGAR PRODUCTO")
        
        try:
            nombre = input("\nNombre del producto: ").strip()
            precio = float(input("Precio unitario: $"))
            cantidad = int(input("Cantidad: "))
            descuento = float(input("Descuento aplicable: $"))
            fecha_str = input("Fecha de vencimiento (YYYY-MM-DD): ").strip()
            fecha = date.fromisoformat(fecha_str)
            
            producto = self.sistema.ingresar_producto(nombre, precio, cantidad, descuento, fecha)
            print(f"\n✓ Producto agregado exitosamente con ID: {producto.id}")
        except ValueError as e:
            print(f"\n✗ Valor inválido: {e}")
        except FechaVencimientoInvalidaError as e:
            print(f"\n✗ {e}")
        
        self.pausa()

    def editar_producto(self):
        if not self.usuario_actual.es_administrador():
            print("\n✗ No tienes permisos para editar productos.")
            self.pausa()
            return
        
        self.limpiar_pantalla()
        self.mostrar_titulo("✏️  EDITAR PRODUCTO")
        
        try:
            id_producto = int(input("\nID del producto a editar: "))
            producto = self.sistema.obtener_producto(id_producto)
            
            print(f"\nProducto actual:")
            print(f"   Nombre: {producto.nombre}")
            print(f"   Precio: ${producto.precio_unitario}")
            print(f"   Cantidad: {producto.cantidad}")
            print(f"   Descuento: ${producto.descuento_aplicable}")
            print(f"   Vencimiento: {producto.fecha_vencimiento}")
            
            print("\nDeja vacío para no cambiar un campo:")
            nombre = input("Nuevo nombre: ").strip() or None
            precio = input("Nuevo precio: ").strip()
            cantidad = input("Nueva cantidad: ").strip()
            descuento = input("Nuevo descuento: ").strip()
            fecha_str = input("Nueva fecha de vencimiento: ").strip()
            
            cambios = {}
            if nombre:
                cambios['nombre'] = nombre
            if precio:
                cambios['precio_unitario'] = float(precio)
            if cantidad:
                cambios['cantidad'] = int(cantidad)
            if descuento:
                cambios['descuento_aplicable'] = float(descuento)
            if fecha_str:
                cambios['fecha_vencimiento'] = date.fromisoformat(fecha_str)
            
            if cambios:
                self.sistema.editar_producto(id_producto, self.usuario_actual, **cambios)
                print(f"\n✓ Producto actualizado exitosamente.")
            else:
                print(f"\n⚠️  No se realizaron cambios.")
        except (ValueError, ProductoNoEncontradoError, FechaVencimientoInvalidaError) as e:
            print(f"\n✗ {e}")
        
        self.pausa()

    def eliminar_producto(self):
        if not self.usuario_actual.es_administrador():
            print("\n✗ No tienes permisos para eliminar productos.")
            self.pausa()
            return
        
        self.limpiar_pantalla()
        self.mostrar_titulo("🗑️  ELIMINAR PRODUCTO")
        
        try:
            id_producto = int(input("\nID del producto a eliminar: "))
            producto = self.sistema.obtener_producto(id_producto)
            
            print(f"\nProducto a eliminar:")
            print(f"   ID: {producto.id}")
            print(f"   Nombre: {producto.nombre}")
            print(f"   Valor: ${producto.valor_total_stock():.2f}")
            
            confirmar = input("\n¿Estás seguro? (s/n): ").strip().lower()
            if confirmar == 's':
                self.sistema.eliminar_producto(id_producto, self.usuario_actual)
                print(f"\n✓ Producto eliminado exitosamente.")
            else:
                print(f"\n⚠️  Operación cancelada.")
        except (ValueError, ProductoNoEncontradoError, PermisoDenegadoError) as e:
            print(f"\n✗ {e}")
        
        self.pausa()

    def ver_alertas(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("⚠️  ALERTAS DE VENCIMIENTO")
        
        alertas = self.sistema.alertas_por_vencer()
        if not alertas:
            print("\n✓ No hay productos próximos a vencer en los próximos 7 días.")
        else:
            print(f"\n🔔 Se encontraron {len(alertas)} producto(s) próximo a vencer:\n")
            for p in alertas:
                print(f"   🟡 {p.nombre} - Vence en {p.dias_para_vencer()} días ({p.fecha_vencimiento})")
                print(f"      Cantidad: {p.cantidad} | Valor: ${p.valor_total_stock():.2f}")
        
        self.pausa()

    def reporte_mermas(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("📉 REPORTE DE MERMAS")
        
        reporte = self.sistema.reporte_mermas()
        
        print(f"\n🔴 Productos Vencidos: {len(reporte['vencidos'])}")
        for p in reporte['vencidos']:
            print(f"   - {p.nombre} (hace {abs(p.dias_para_vencer())} días)")
        
        print(f"\n🟡 Productos por Vencer (7 días): {len(reporte['por_vencer_7_dias'])}")
        for p in reporte['por_vencer_7_dias']:
            print(f"   - {p.nombre} (en {p.dias_para_vencer()} días)")
        
        print(f"\n💰 Valor Total en Riesgo: ${reporte['valor_total_en_riesgo']:,.2f}")
        
        self.pausa()

    def gestionar_usuarios(self):
        if not self.usuario_actual.es_administrador():
            print("\n✗ No tienes permisos para gestionar usuarios.")
            self.pausa()
            return
        
        while True:
            self.limpiar_pantalla()
            self.mostrar_titulo("👥 GESTIÓN DE USUARIOS")
            
            print("\n┌─ OPCIONES:")
            print("│  1. Listar Usuarios")
            print("│  2. Crear Nuevo Usuario")
            print("│  0. Volver al Menú Principal")
            print("└─")
            
            opcion = input("\nElige una opción: ").strip()
            
            if opcion == '1':
                self.listar_usuarios()
            elif opcion == '2':
                self.crear_usuario()
            elif opcion == '0':
                break
            else:
                print("✗ Opción no válida")
                self.pausa()

    def listar_usuarios(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("👥 LISTA DE USUARIOS")
        
        usuarios = self.sistema.listar_usuarios()
        print(f"\n{'ID':<5} {'Nombre':<25} {'Perfil':<15}")
        print("-" * 45)
        for u in usuarios:
            print(f"{u.id:<5} {u.nombre:<25} {u.perfil:<15}")
        
        self.pausa()

    def crear_usuario(self):
        self.limpiar_pantalla()
        self.mostrar_titulo("➕ CREAR NUEVO USUARIO")
        
        try:
            nombre = input("\nNombre del usuario: ").strip()
            print("Perfil: (1) Administrador, (2) Operador")
            perfil_opcion = input("Selecciona: ").strip()
            perfil = "Administrador" if perfil_opcion == '1' else "Operador"
            contraseña = input("Contraseña: ").strip()
            
            usuario = self.sistema.crear_usuario(nombre, perfil, contraseña, self.usuario_actual)
            print(f"\n✓ Usuario '{usuario.nombre}' creado exitosamente con ID: {usuario.id}")
        except (ValueError, PermisoDenegadoError) as e:
            print(f"\n✗ {e}")
        
        self.pausa()

    def ejecutar(self):
        try:
            self.sistema.cargar_datos()
        except Exception:
            pass
        
        self.login()
        self.menu_principal()


if __name__ == "__main__":
    interfaz = InterfazUsuario()
    interfaz.ejecutar()
