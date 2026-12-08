"""Genera el documento del proyecto final (PDF y Word) y el CSV para Jira.

Uso:  python generar_documento.py "Nombre completo" "Matrícula"
Requiere: pip install reportlab python-docx   (y las fuentes Calibri de Windows)
"""

import csv
import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate, Frame, Image, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer, Table,
)
from reportlab.platypus.tableofcontents import TableOfContents

AQUI = Path(__file__).parent
EVIDENCIAS = AQUI / "evidencias"
NOMBRE = sys.argv[1] if len(sys.argv) > 1 else "Arian Ernesto Romero Piron"
MATRICULA = sys.argv[2] if len(sys.argv) > 2 else "20250896"
TITULO = "SysCol: sistema de inventario, ventas y fiao para colmados"
FECHA = "8 de diciembre de 2026"

# id, épica, historia, criterios de aceptación, puntos, sprint
HISTORIAS = [
    ("HU-01", "E1", "Como dueño quiero registrar mi colmado para empezar a usar el sistema.",
     "Se crea la cuenta con rol dueño. La contraseña exige 12 caracteres o más. Un correo repetido se rechaza.", 3, 1),
    ("HU-02", "E1", "Como usuario quiero iniciar y cerrar sesión para proteger mis datos.",
     "Con datos correctos entro al punto de venta. Con una contraseña incorrecta veo un mensaje de error y no entro.", 3, 1),
    ("HU-03", "E1", "Como dueño quiero crear empleados con rol para delegar tareas.",
     "Puedo crear cajeros y administradores. Un cajero no ve las funciones del dueño. Un usuario desactivado pierde el acceso.", 5, 1),
    ("HU-04", "E2", "Como dueño quiero registrar categorías y productos para organizar el inventario.",
     "El producto queda con categoría, costo y precio de venta y aparece en el inventario.", 5, 1),
    ("HU-05", "E2", "Como dueño quiero ajustar existencias indicando el motivo para saber por qué cambian.",
     "El ajuste actualiza las unidades disponibles y queda registrado con su motivo. El stock nunca queda negativo.", 3, 1),
    ("HU-06", "E4", "Como colmadero quiero registrar clientes con límite de crédito para controlar el fiao.",
     "El cliente queda guardado con nombre, teléfono y límite.", 3, 2),
    ("HU-07", "E3", "Como cajero quiero vender en efectivo y ver el recibo para atender rápido.",
     "El sistema calcula el total, descuenta el stock y muestra un recibo.", 8, 2),
    ("HU-08", "E3", "Como cajero quiero vender a fiao respetando el límite para no acumular deudas excesivas.",
     "Una venta que supera el límite se rechaza. Una venta dentro del límite crea la deuda del cliente.", 8, 2),
    ("HU-09", "E4", "Como colmadero quiero registrar abonos parciales para saber cuánto falta por cobrar.",
     "El abono reduce el saldo pendiente. No se acepta un abono mayor que la deuda.", 5, 2),
    ("HU-10", "E3", "Como dueño quiero consultar el historial de ventas para revisar lo vendido.",
     "Cada venta aparece con fecha, forma de pago, total y acceso a su recibo.", 3, 3),
    ("HU-11", "E5", "Como dueño quiero un reporte por período para tomar decisiones.",
     "Muestra total vendido, cantidad de ventas, productos más vendidos y fiao pendiente.", 5, 3),
    ("HU-12", "E6", "Como colmadero quiero usar el sistema desde el celular para vender sin computadora.",
     "En una pantalla de 390 px de ancho se puede navegar sin desplazamiento horizontal.", 5, 3),
]
EPICAS = {
    "E1": "Acceso y usuarios", "E2": "Inventario", "E3": "Ventas",
    "E4": "Clientes y fiao", "E5": "Reportes", "E6": "Experiencia móvil",
}
TAREAS = {
    "HU-01": ["Crear tablas de colmado y usuario", "Programar el registro y su formulario"],
    "HU-02": ["Programar el inicio de sesión con token", "Mostrar errores y cerrar sesión"],
    "HU-03": ["Definir permisos por rol", "Crear la pantalla Mi equipo"],
    "HU-04": ["Crear tablas de categoría y producto", "Crear los formularios de inventario"],
    "HU-05": ["Registrar movimientos de stock", "Impedir existencias negativas"],
    "HU-06": ["Crear la tabla de clientes", "Crear la pantalla de clientes"],
    "HU-07": ["Programar la venta como una sola transacción", "Crear el carrito y el recibo"],
    "HU-08": ["Validar el límite de crédito", "Generar la deuda al vender"],
    "HU-09": ["Programar los abonos", "Crear la pantalla Fiao y abonos"],
    "HU-10": ["Consultar ventas paginadas", "Crear la pantalla de historial"],
    "HU-11": ["Calcular totales por período", "Crear la pantalla de reportes"],
    "HU-12": ["Adaptar el diseño a pantallas pequeñas", "Probar en 390 px"],
}


def contenido():
    """Lista de bloques que comparten el PDF y el Word."""
    b = []
    h1 = lambda t: b.append(("h1", t))
    h2 = lambda t: b.append(("h2", t))
    p = lambda t: b.append(("p", t))
    ul = lambda *t: b.append(("ul", t))
    tabla = lambda filas, anchos: b.append(("tabla", filas, anchos))

    h1("1. Introducción")
    p("Muchos colmados dominicanos todavía anotan en libretas lo que venden, lo que les queda y lo que les deben. "
      "Cuando la libreta se pierde o se escribe mal, el dueño pierde dinero y no puede saber quién le debe. SysCol "
      "reúne en una aplicación web el **inventario**, el **punto de venta** y el control del crédito informal, conocido como **fiao**.")
    p("Este documento presenta la planificación del proyecto, su organización con el marco **Scrum**, el **plan de pruebas** "
      "y la evidencia de las pruebas automatizadas. SysCol se usa como sistema modelo y parte de un desarrollo previo "
      "realizado en equipo, opción que el enunciado permite al admitir trabajos de materias anteriores. El historial "
      "del repositorio conserva la autoría de cada aporte.")

    h1("2. Estrategia de trabajo")
    h2("2.1 Nombre del proyecto")
    p(TITULO + ".")
    h2("2.2 Tecnologías por aplicar")
    tabla([["Capa", "Tecnología", "Para qué se usa"],
           ["Interfaz", "Angular y TypeScript", "Pantallas adaptables a computadora y celular"],
           ["Servidor", "Python y FastAPI", "Reglas del negocio y API"],
           ["Datos", "PostgreSQL, SQLAlchemy y Alembic", "Almacenamiento y migraciones"],
           ["Seguridad", "JWT y contraseñas con hash", "Autenticación"],
           ["Despliegue", "Docker Compose", "Instalación repetible"],
           ["Control de versiones", "Git y GitHub", "Historial e integración continua"]], [3.5, 5.5, 7.5])
    h2("2.3 Objetivo del proyecto")
    p("**Objetivo general:** ofrecer al colmadero una herramienta sencilla para controlar existencias, ventas y deudas de "
      "sus clientes, y reemplazar las anotaciones en papel.")
    p("**Objetivos específicos:**")
    ul("Registrar productos y mantener actualizadas sus existencias.",
       "Registrar ventas en efectivo, tarjeta, transferencia o fiao.",
       "Controlar el límite de crédito y los abonos de cada cliente.",
       "Mostrar reportes de ventas y de dinero pendiente por cobrar.")
    h2("2.4 Alcance del proyecto")
    p("**Dentro del alcance:**")
    ul("Cuentas de dueño, administrador y cajero, con los datos de cada colmado separados.",
       "Inventario, punto de venta, recibos internos, clientes, fiao, abonos y reportes.",
       "Uso desde navegador en computadora y celular.")
    p("**Fuera del alcance de la primera versión:**")
    ul("Emisión de facturas electrónicas fiscales; los recibos son comprobantes internos.",
       "Cobro real con tarjeta o confirmación bancaria; solo se registra la forma de pago.",
       "Envío automático de mensajes por WhatsApp (requiere un proveedor de pago).",
       "Aplicación nativa para tiendas móviles y funcionamiento sin conexión.")
    h2("2.5 Cronograma del proyecto")
    tabla([["Actividad", "Inicio", "Fin", "Responsable"],
           ["Preparación: repositorio, Docker y base de datos", "24/07/2026", "02/10/2026", "Desarrollador"],
           ["Sprint 1: acceso e inventario", "05/10/2026", "16/10/2026", "Desarrollador"],
           ["Sprint 2: ventas y fiao", "19/10/2026", "30/10/2026", "Desarrollador"],
           ["Sprint 3: historial, reportes y móvil", "02/11/2026", "13/11/2026", "Desarrollador"],
           ["Sprint 4: pruebas y automatización", "16/11/2026", "27/11/2026", "Probador (QA)"],
           ["Cierre: documento, video y entrega", "30/11/2026", "11/12/2026", "Scrum Master"]], [8, 2.5, 2.5, 3.5])
    h2("2.6 Definición del primer Release")
    p("La versión 1.0 permite que un colmado se registre, cree empleados, cargue su inventario, venda al contado o a "
      "fiao, cobre abonos y consulte historial y reportes desde computadora o celular. Incluye las historias HU-01 a HU-12.")
    p("**Requerimientos funcionales:**")
    tabla([["ID", "Requerimiento", "Historia"]] + [
        [f"RF-{i:02d}", texto, hu] for i, (hu, texto) in enumerate([
            ("HU-01", "Registrar un colmado con su cuenta de dueño."),
            ("HU-02", "Autenticar usuarios y cerrar sesión."),
            ("HU-03", "Administrar empleados y permisos por rol."),
            ("HU-04", "Administrar categorías y productos."),
            ("HU-05", "Ajustar existencias con un motivo."),
            ("HU-06", "Administrar clientes y su límite de crédito."),
            ("HU-07", "Registrar ventas y mostrar el recibo."),
            ("HU-08", "Vender a fiao sin superar el límite."),
            ("HU-09", "Registrar abonos a deudas."),
            ("HU-10", "Consultar el historial de ventas."),
            ("HU-11", "Generar reportes por período."),
            ("HU-12", "Operar el sistema desde un celular."),
        ], 1)], [2, 12, 2.5])
    p("**Requerimientos no funcionales:**")
    tabla([["ID", "Requerimiento", "Historias"],
           ["RNF-01", "Seguridad: contraseñas guardadas con hash y sesiones con token que expira (60 minutos por defecto).", "HU-01, HU-02"],
           ["RNF-02", "Privacidad: un colmado no puede ver los datos de otro.", "HU-01, HU-03"],
           ["RNF-03", "Integridad: ventas y abonos simultáneos no dejan stock ni saldos negativos.", "HU-07, HU-09"],
           ["RNF-04", "Usabilidad: interfaz en español, sin desborde horizontal a 390 px.", "HU-12"],
           ["RNF-05", "Portabilidad: el sistema se instala con Docker Compose.", "Todas"],
           ["RNF-06", "Mantenibilidad: análisis estático y pruebas en integración continua.", "Todas"]], [2, 11.5, 3])

    h1("3. Metodología Scrum")
    h2("3.1 Equipo de trabajo")
    p("Por tratarse de una entrega individual, el autor asume los cuatro roles. La tabla describe lo que exige cada uno.")
    tabla([["Rol", "Habilidades requeridas", "Responsabilidades"],
           ["Product Owner", "Conocer el negocio del colmado y priorizar", "Mantener el Product Backlog y aceptar las historias"],
           ["Scrum Master", "Dominio de Scrum y facilitación", "Organizar las ceremonias y quitar obstáculos"],
           ["Desarrollador", "Python, Angular, SQL, Git", "Diseñar, programar y revisar el incremento"],
           ["Probador (QA)", "Diseño de casos, pytest, Playwright", "Ejecutar pruebas y reportar defectos"]], [3, 6, 7.5])
    h2("3.2 Herramientas de trabajo")
    tabla([["Herramienta", "Uso"],
           ["Jira", "Épicas, historias, tareas, sprints y tablero"],
           ["GitHub", "Repositorio, ramas y pull requests"],
           ["GitHub Actions", "Integración continua"],
           ["Visual Studio Code", "Edición del código"],
           ["Docker Desktop", "Entorno de ejecución"],
           ["Microsoft Teams", "Reuniones"]], [5, 11.5])
    h2("3.3 Épicas")
    tabla([["Épica", "Nombre", "Historias"]] + [
        [e, n, ", ".join(h[0] for h in HISTORIAS if h[1] == e)] for e, n in EPICAS.items()], [2, 6.5, 8])
    h2("3.4 Ceremonias de Scrum")
    p("Sprints de dos semanas. El Daily Scrum se realiza de lunes a viernes a las 8:00 p. m. durante 15 minutos.")
    tabla([["Sprint", "Sprint Planning", "Daily Scrum", "Sprint Review", "Retrospectiva"],
           ["1", "05/10/2026", "06/10 al 15/10", "16/10/2026", "16/10/2026"],
           ["2", "19/10/2026", "20/10 al 29/10", "30/10/2026", "30/10/2026"],
           ["3", "02/11/2026", "03/11 al 12/11", "13/11/2026", "13/11/2026"],
           ["4", "16/11/2026", "17/11 al 26/11", "27/11/2026", "27/11/2026"]], [2, 3.5, 4, 3.5, 3.5])
    h2("3.5 Historias de usuario")
    puntos = sum(h[4] for h in HISTORIAS)
    p(f"Los puntos siguen la serie de Fibonacci y miden esfuerzo relativo, no horas. Total: {puntos} puntos.")
    tabla([["ID", "Historia", "Criterios de aceptación", "Pts", "Sprint"]] + [
        [i, historia, criterios, str(pts), str(s)] for i, _, historia, criterios, pts, s in HISTORIAS],
        [1.9, 5.1, 6.3, 1.3, 2.0])
    h2("3.6 Tareas por ejecutar")
    filas = [["Tarea", "Historia", "Descripción"]]
    for hu, tareas in TAREAS.items():
        for t in tareas:
            filas.append([f"T-{len(filas):02d}", hu, t])
    tabla(filas, [2, 2.5, 12])

    h1("4. Plan de pruebas")
    h2("4.1 Requerimientos a probar")
    p("Se prueban los requerimientos de la sección 2.6. Esta matriz indica qué prueba cubre cada uno.")
    tabla([["Requerimiento", "Historia", "Prueba que lo cubre"]] +
          [[f"RF-{i:02d}", h[0], f"CP-{i:02d} (historias.cjs)"] for i, h in enumerate(HISTORIAS, 1)] +
          [["RNF-01", "HU-02", "CP-02 y test_roles_and_disabled_user"],
           ["RNF-02", "HU-01", "test_rejections_rollback_and_isolation"],
           ["RNF-03", "HU-07, HU-09", "test_concurrency.py (dos pruebas)"],
           ["RNF-04", "HU-12", "CP-12"],
           ["RNF-05", "Todas", "Trabajo compose de GitHub Actions"],
           ["RNF-06", "Todas", "ruff y pytest en GitHub Actions"]], [3.5, 3.5, 9.5])
    h2("4.2 Criterios de aceptación y rechazo")
    p("Un caso se **aprueba** cuando el resultado obtenido coincide con el esperado y no aparecen errores en la página. "
      "Se **rechaza** cuando difiere, el sistema se detiene o queda un dato incorrecto.")
    tabla([["Severidad", "Ejemplo", "Efecto en el Release"],
           ["Crítica", "Pérdida de dinero o datos visibles a otro colmado", "Bloquea la entrega"],
           ["Alta", "No se puede completar una venta", "Bloquea la entrega"],
           ["Media", "Un reporte muestra un dato incompleto", "Se corrige en el siguiente sprint"],
           ["Baja", "Detalle visual", "Pasa al backlog"]], [3, 8, 5.5])
    p("El Release se acepta con el 100 % de las pruebas automatizadas aprobadas y ningún defecto crítico o alto abierto.")
    h2("4.3 Herramientas de pruebas y justificación")
    tabla([["Herramienta", "Tipo de prueba", "Por qué se eligió"],
           ["pytest", "API y reglas de negocio", "Usa el mismo lenguaje del servidor y permite preparar una base limpia por prueba"],
           ["Playwright", "Extremo a extremo en navegador", "Maneja un navegador real, espera a los elementos, toma capturas y graba video"],
           ["ruff", "Análisis estático", "Rápido y detecta errores antes de ejecutar"],
           ["GitHub Actions", "Integración continua", "Repite las pruebas en cada cambio, en una máquina limpia"],
           ["Chrome", "Pruebas manuales", "Navegador de uso común entre los usuarios"]], [3.5, 4.5, 8.5])
    h2("4.4 Cronograma de ejecución")
    tabla([["Prueba", "Tipo", "Inicio", "Fin"],
           ["API y reglas de negocio", "Automatizada", "16/11/2026", "20/11/2026"],
           ["Concurrencia y migraciones", "Automatizada", "19/11/2026", "24/11/2026"],
           ["Historias de usuario en navegador", "Automatizada", "23/11/2026", "27/11/2026"],
           ["Recorrido exploratorio e impresión", "Manual", "30/11/2026", "04/12/2026"],
           ["Regresión final y evidencias", "Automatizada y manual", "07/12/2026", "09/12/2026"]], [7, 4.5, 2.5, 2.5])
    h2("4.5 Plantilla para casos de prueba")
    tabla([["Campo", "Contenido"],
           ["ID y nombre", "CP-XX, nombre corto"], ["Historia relacionada", "HU-XX"],
           ["Precondiciones", "Datos o estado necesarios"], ["Pasos", "Acciones numeradas"],
           ["Resultado esperado", "Lo que debe ocurrir"], ["Resultado obtenido", "Lo que ocurrió"],
           ["Estado", "Aprobado, rechazado o pendiente"], ["Ejecutado por y fecha", "Rol y día"],
           ["Defecto y severidad", "Si aplica"]], [5, 11.5])
    p("Casos manuales documentados con la plantilla y ejecutados en Brave el 8 de diciembre de 2026:")
    tabla([["ID", "Pasos", "Resultado esperado", "Obtenido", "Estado"],
           ["CM-01", "Abrir un recibo y pulsar Imprimir", "La vista de impresión muestra el recibo", "La vista mostró el recibo número 9 por RD$70", "Aprobado"],
           ["CM-02", "En Reportes, pulsar Exportar CSV", "Se descarga un archivo con las ventas", "CSV con las ventas 8 y 9, total RD$105", "Aprobado"],
           ["CM-03", "Entrar como cajero", "No aparecen Reportes ni Mi equipo", "El menú del cajero no los muestra", "Aprobado"],
           ["CM-04", "Buscar un producto sin escribir acentos", "El producto aparece en los resultados", "Al buscar azucar apareció Azúcar", "Aprobado"]],
          [1.8, 4.5, 4.8, 3, 2.4])
    h2("4.6 Equipo de pruebas y responsabilidades")
    tabla([["Pruebas", "Ejecuta", "Revisa"],
           ["pytest y ruff", "Desarrollador", "Probador (QA)"],
           ["historias.cjs (CP-01 a CP-12)", "Probador (QA)", "Product Owner"],
           ["Manuales (CM-01 a CM-04)", "Probador (QA)", "Product Owner"],
           ["Integración continua", "GitHub Actions", "Scrum Master"]], [7.5, 4.5, 4.5])
    h2("4.7 Plan de automatización")
    p("La estrategia sigue la **pirámide de pruebas**: muchas pruebas rápidas sobre el servidor y pocas en el navegador, "
      "que recorren los flujos completos que importan al usuario.")
    ul("Servidor: pytest verifica ventas, crédito, abonos, roles, validaciones, concurrencia y migraciones.",
       "Navegador: el archivo historias.cjs tiene un bloque por historia de usuario y guarda una captura de cada una.",
       "Datos: cada ejecución crea un colmado con un correo nuevo, así no depende de ejecuciones anteriores.",
       "Integración: GitHub Actions ejecuta el análisis estático, pytest, la compilación y una prueba de navegador.")
    h2("4.8 Ejecución y resultados")
    p("Ejecución local del 8 de diciembre de 2026: pytest sobre PostgreSQL 17 aprobó 12 de 12 pruebas y el recorrido "
      "de historias aprobó 12 de 12. Salida de la consola:")
    b.append(("codigo", """pytest -v
test_business.py     sale_credit_payment_and_reports            PASSED
test_business.py     rejections_rollback_and_isolation          PASSED
test_business.py     roles_and_disabled_user                    PASSED
test_business.py     pagination_and_input_validation            PASSED
test_business.py     search_finds_customers_beyond_first_page   PASSED
test_business.py     search_ignores_case_accents_and_wildcards  PASSED
test_business.py     itbis_fiscal_data_summary_and_export       PASSED
test_concurrency.py  concurrent_sales_never_oversell            PASSED
test_concurrency.py  concurrent_payments_do_not_overpay         PASSED
test_migrations.py   upgrade_legacy_accounts_without_losing     PASSED
test_whatsapp.py     disabled_reminders_never_connect           PASSED
test_whatsapp.py     reminders_claim_once_and_handle_uncertain  PASSED
=================== 12 passed, 2 warnings ===================""".splitlines()))
    resultados = json.loads((EVIDENCIAS / "resultados.json").read_text(encoding="utf-8"))
    assert len(resultados) == 12, "Ejecuta historias.cjs: faltan historias aprobadas"
    p("Resultado de los casos automatizados de navegador (ejecutados por el rol Probador):")
    tabla([["Caso", "Historia", "Nombre", "Estado"]] +
          [[f"CP-{i:02d}", r["id"], r["title"], "Aprobado"] for i, r in enumerate(resultados, 1)], [2, 2.5, 9, 3])
    p("Evidencia: capturas tomadas automáticamente por la prueba al terminar cada historia.")
    for i, r in enumerate(resultados, 1):
        b.append(("imagen", EVIDENCIAS / f"{r['id']}.png", f"Figura {i}. {r['id']}: {r['title']}."))

    h1("5. Demostración y entregables")
    p("El video muestra el incremento del primer Release recorriendo las doce historias. Los enlaces al repositorio, "
      "a Jira, al código de las pruebas y al video se entregan en el campo de texto en línea de la plataforma.")

    h1("6. Conclusión")
    p("Entendí que dividir SysCol en **épicas** e **historias** permite ordenar el trabajo por valor: primero el acceso y el inventario, "
      "después las ventas y el fiao, y al final los reportes. Escribir criterios de aceptación concretos facilitó "
      "convertir cada historia en una prueba, como la venta a fiao que debe rechazarse al superar el límite.")
    p("La **automatización** confirma en pocos minutos que un cambio no dañó lo que ya funcionaba. Las pruebas de "
      "concurrencia son especialmente útiles porque ese tipo de error rara vez aparece en una prueba manual. Quedan "
      "pendientes la facturación electrónica, el envío real de recordatorios y una prueba piloto en un colmado.")

    h1("7. Bibliografía")
    for ref in [
        "Cohn, M. (2004). *User stories applied: For agile software development*. Addison-Wesley.",
        "Schwaber, K. y Sutherland, J. (2020). *La guía de Scrum*.",
        "Angular. (2026). *Documentación oficial de Angular*.",
        "FastAPI. (2026). *Documentación oficial de FastAPI*.",
        "Microsoft. (2026). *Documentación de Playwright*.",
        "PostgreSQL Global Development Group. (2026). *Documentación de PostgreSQL*.",
        "pytest. (2026). *Documentación oficial de pytest*.",
    ]:
        b.append(("ref", ref))
    return b


LOGO = AQUI / "logo-itla.png"
PORTADA = [
    ("Nombre", NOMBRE),
    ("Matrícula", f"{MATRICULA[:4]}-{MATRICULA[4:]}"),
    ("Carrera", "Tecnología en Software"),
    ("Periodo académico", "5to Cuatrimestre"),
    ("Nombre del proyecto", TITULO),
    ("Nombre del Profesor", "Kelyn Tejada"),
    ("Fecha de entrega", "08/12/2026"),
    ("Asignatura", "Programación III"),
    ("Institución", "Instituto Tecnológico de las Américas (ITLA)"),
]


def marcar(texto):
    """**negrita** y *cursiva* a las etiquetas que entiende el PDF."""
    texto = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)
    return re.sub(r"\*(.+?)\*", r"<i>\1</i>", texto)


def runs(parrafo, texto):
    """Lo mismo para Word."""
    for trozo in re.split(r"(\*\*.+?\*\*|\*.+?\*)", texto):
        if trozo:
            marca = 2 if trozo.startswith("**") else 1 if trozo.startswith("*") else 0
            run = parrafo.add_run(trozo[marca:len(trozo) - marca])
            run.bold, run.italic = marca == 2, marca == 1
    return parrafo


def generar_pdf(bloques, destino):
    fuentes = Path("C:/Windows/Fonts")
    for nombre, archivo in [("Calibri", "calibri"), ("Calibri-Bold", "calibrib"), ("Light", "calibril"), ("Calibri-Italic", "calibrii"),
                            ("Calibri-BoldItalic", "calibriz")]:
        pdfmetrics.registerFont(TTFont(nombre, str(fuentes / f"{archivo}.ttf")))
    pdfmetrics.registerFontFamily("Calibri", normal="Calibri", bold="Calibri-Bold", italic="Calibri-Italic",
                                  boldItalic="Calibri-BoldItalic")
    normal = ParagraphStyle("p", fontName="Calibri", fontSize=11, leading=13.4, alignment=TA_JUSTIFY, spaceAfter=7,
                            bulletFontName="Calibri", bulletFontSize=11)
    celda = ParagraphStyle("c", parent=normal, fontSize=11, leading=13.4, alignment=0, spaceAfter=0)
    h1 = ParagraphStyle("h1", fontName="Light", fontSize=16, leading=20, spaceBefore=8, spaceAfter=10, keepWithNext=1)
    h2 = ParagraphStyle("h2", parent=h1, spaceAfter=6)
    portada = ParagraphStyle("portada", parent=normal, alignment=TA_CENTER, spaceAfter=18)
    referencia = ParagraphStyle("ref", parent=normal, alignment=0, leftIndent=24, firstLineIndent=-24)
    mono = ParagraphStyle("mono", parent=normal, alignment=0, spaceAfter=0)
    ancho = letter[0] - 5 * cm

    class Doc(BaseDocTemplate):
        def afterFlowable(self, f):
            if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
                texto = f.getPlainText()
                self.canv.bookmarkPage(texto)
                self.canv.addOutlineEntry(texto, texto, 0 if f.style.name == "h1" else 1)
                self.notify("TOCEntry", (0 if f.style.name == "h1" else 1, texto, self.page, texto))

    def numero(canvas, doc):
        if doc.page > 1:
            canvas.setFont("Calibri", 11)
            canvas.drawCentredString(letter[0] / 2, 1.4 * cm, str(doc.page))

    doc = Doc(str(destino), pagesize=letter, title=TITULO, author=NOMBRE)
    doc.addPageTemplates(PageTemplate(
        frames=Frame(2.5 * cm, 2.3 * cm, ancho, letter[1] - 4.6 * cm, 0, 0, 0, 0), onPage=numero))
    indice = TableOfContents(levelStyles=[
        ParagraphStyle("t1", fontName="Calibri-Bold", fontSize=11, leading=15),
        ParagraphStyle("t2", fontName="Calibri", fontSize=11, leading=14, leftIndent=18),
    ])
    flujo = [Spacer(1, 1.5 * cm), Image(str(LOGO), 7 * cm, 7 * cm * 130 / 225), Spacer(1, 2 * cm)]
    flujo += [Paragraph(f"<b>{etiqueta}:</b> {valor}", portada) for etiqueta, valor in PORTADA]
    flujo += [PageBreak(), Paragraph("Índice temático", ParagraphStyle("titulo", parent=h1)), indice, PageBreak()]
    for b in bloques:
        tipo = b[0]
        if tipo in ("h1", "h2"):
            if tipo == "h1" and not b[1].startswith("1. "):
                flujo.append(PageBreak())
            flujo.append(Paragraph(b[1], h1 if tipo == "h1" else h2))
        elif tipo == "p":
            flujo.append(Paragraph(marcar(b[1]), normal))
        elif tipo == "ref":
            flujo.append(Paragraph(marcar(b[1]), referencia))
        elif tipo == "ul":
            flujo += [Paragraph(t, normal, bulletText="•") for t in b[1]]
        elif tipo == "codigo":
            flujo += [Paragraph(re.sub(r" {2,}", " — ", l), mono) for l in b[1]] + [Spacer(1, 8)]
        elif tipo == "tabla":
            filas = [[Paragraph(f"<b>{c}</b>" if i == 0 else c, celda) for c in fila] for i, fila in enumerate(b[1])]
            total = sum(b[2])
            flujo += [Table(filas, colWidths=[ancho * a / total for a in b[2]], repeatRows=1, style=[
                ("GRID", (0, 0), (-1, -1), 1, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]), Spacer(1, 10)]
        elif tipo == "imagen":
            w, h = ImageReader(str(b[1])).getSize()
            escala = min(ancho * 0.85 / w, 8.5 * cm / h)
            flujo.append(KeepTogether([Image(str(b[1]), w * escala, h * escala),
                                       Paragraph(b[2], ParagraphStyle("pie", parent=celda, alignment=TA_CENTER)),
                                       Spacer(1, 10)]))
    doc.multiBuild(flujo)


def campo(parrafo, instruccion):
    """Inserta un campo de Word (número de página o índice)."""
    for tipo, texto in [("begin", None), (None, instruccion), ("separate", None), ("end", None)]:
        run = parrafo.add_run()
        if tipo:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tipo)
        else:
            el = OxmlElement("w:instrText")
            el.text = texto
        run._r.append(el)


def generar_word(bloques, destino):
    doc = Document()
    # Word y Google Docs: Arial en negro; el índice lo inserta el autor a partir de los encabezados.
    for nombre, fuente, tam in [("Normal", "Arial", 11), ("Heading 1", "Arial", 16), ("Heading 2", "Arial", 13),
                                ("List Bullet", "Arial", 11)]:
        estilo = doc.styles[nombre]
        estilo.font.name, estilo.font.size = fuente, Pt(tam)
        estilo.font.color.rgb = RGBColor(0, 0, 0)
        if nombre != "Normal":
            estilo.font.bold = nombre.startswith("Heading")
        fonts = estilo.element.get_or_add_rPr().get_or_add_rFonts()
        for attr in list(fonts.attrib):
            del fonts.attrib[attr]
        for attr in ("w:ascii", "w:hAnsi", "w:cs"):
            fonts.set(qn(attr), fuente)
        estilo.paragraph_format.line_spacing = 1.0
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Cm(2.5)
    sec.different_first_page_header_footer = True
    pie = sec.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    campo(pie, "PAGE")
    doc.add_picture(str(LOGO), width=Cm(7))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    for etiqueta, valor in PORTADA:
        par = runs(doc.add_paragraph(), f"**{etiqueta}:** {valor}")
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.space_after = Pt(18)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    titulo = doc.add_paragraph().add_run("Índice temático")
    titulo.bold, titulo.font.size = True, Pt(16)
    for b in bloques:
        if b[0] in ("h1", "h2"):
            if b[0] == "h1":
                doc.add_page_break()
            doc.add_heading(b[1], int(b[0][1]))
        elif b[0] == "p":
            runs(doc.add_paragraph(), b[1]).alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif b[0] == "ref":
            formato = runs(doc.add_paragraph(), b[1]).paragraph_format
            formato.left_indent, formato.first_line_indent = Cm(0.9), Cm(-0.9)
        elif b[0] == "ul":
            for t in b[1]:
                doc.add_paragraph(t, style="List Bullet").alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif b[0] == "codigo":
            run = doc.add_paragraph().add_run("\n".join(re.sub(r" {2,}", " — ", linea) for linea in b[1]))
            run.font.size = Pt(9)
        elif b[0] == "tabla":
            tabla = doc.add_table(rows=len(b[1]), cols=len(b[2]), style="Table Grid")
            for i, fila in enumerate(b[1]):
                for j, texto in enumerate(fila):
                    c = tabla.cell(i, j)
                    c.width = Cm(16 * b[2][j] / sum(b[2]))
                    run = c.paragraphs[0].add_run(texto)
                    run.font.size, run.bold = Pt(10), i == 0
            doc.add_paragraph()
        elif b[0] == "imagen":
            ancho, alto = ImageReader(str(b[1])).getSize()
            doc.add_picture(str(b[1]), height=Cm(min(8.5, 13.5 * alto / ancho)))
            doc.add_paragraph(b[2]).alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.save(destino)


def generar_csv(destino):
    """CSV para Jira: Configuración > Sistema > Importación de sistema externo > CSV."""
    with open(destino, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Issue Id", "Parent Id", "Issue Type", "Summary", "Description", "Story Points"])
        ids = {}
        for n, (e, nombre) in enumerate(EPICAS.items(), 1):
            ids[e] = n
            w.writerow([n, "", "Epic", nombre, "", ""])
        siguiente = 100
        for hu, e, historia, criterios, puntos, sprint in HISTORIAS:
            siguiente += 1
            padre = siguiente
            w.writerow([padre, ids[e], "Story", f"{hu} {historia}",
                        f"Criterios de aceptación: {criterios}\nSprint {sprint}", puntos])
            for tarea in TAREAS[hu]:
                siguiente += 1
                w.writerow([siguiente, padre, "Sub-task", tarea, "", ""])


if __name__ == "__main__":
    bloques = contenido()
    # La plataforma pide los enlaces en "Texto en línea", nunca dentro del PDF.
    assert "http" not in str(bloques) + str(PORTADA), "El documento no debe llevar enlaces"
    assert len(HISTORIAS) >= 10 and all(h[3] and h[4] and h[0] in TAREAS for h in HISTORIAS)
    generar_pdf(bloques, AQUI / "ProyectoFinal_SysCol.pdf")
    generar_word(bloques, AQUI / "ProyectoFinal_SysCol.docx")
    generar_csv(AQUI / "jira_backlog.csv")
    print("Listo: ProyectoFinal_SysCol.pdf, ProyectoFinal_SysCol.docx y jira_backlog.csv")
