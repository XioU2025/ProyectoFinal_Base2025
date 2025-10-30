import json
import flet as ft
from db_manager import DBManager
from bson import ObjectId

# Intentional optional import for MongoDB support
try:
    from pymongo import MongoClient
    HAVE_PYMONGO = True
except Exception:
    MongoClient = None
    HAVE_PYMONGO = False

def render_table_block(nombre_tabla, columnas, color=ft.Colors.BLUE_900):
    """Devuelve un bloque visual tipo tabla para Flet."""
    return ft.Container(
        content=ft.Column([
            ft.Container(
                ft.Text(nombre_tabla, color=ft.Colors.WHITE, weight=ft.FontWeight.BOLD),
                bgcolor=color,
                padding=ft.padding.all(10),
                border_radius=ft.border_radius.only(top_left=8, top_right=8)
            ),
            ft.Column([ft.Text(col, color=ft.Colors.WHITE70, size=13) for col in columnas], spacing=2, scroll="auto")
        ]),
        width=180,
        bgcolor=ft.Colors.BLUE_GREY_800,
        border_radius=8,
        border=ft.border.all(2, color),
        margin=ft.margin.all(10),
        shadow=ft.BoxShadow(blur_radius=8, color=ft.Colors.BLACK45),
        animate=200,
    )

def render_query_result_grid(result):
    """Renderiza resultados en DataTable."""
    if isinstance(result, tuple) and len(result) == 2:
        columns, rows = result
        if rows and isinstance(rows[0], tuple):
            rows = [list(row) for row in rows]
        return ft.DataTable(
            columns=[ft.DataColumn(ft.Text(str(col), weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_900)) for col in columns],
            rows=[
                ft.DataRow(
                    cells=[ft.DataCell(ft.Text(str(cell), color=ft.Colors.WHITE70)) for cell in row]
                ) for row in rows
            ],
            bgcolor=ft.Colors.BLUE_GREY_800,
            border_radius=8,
            heading_row_color=ft.Colors.BLUE_100,
            heading_text_style=ft.TextStyle(weight=ft.FontWeight.BOLD),
            data_row_color={"even": ft.Colors.BLUE_GREY_900, "odd": ft.Colors.BLUE_GREY_800},
            show_checkbox_column=False,
        )
    elif isinstance(result, list) and result and isinstance(result[0], tuple):
        num_cols = len(result[0])
        columns = [f"Col{n+1}" for n in range(num_cols)]
        rows = [list(row) for row in result]
        return ft.DataTable(
            columns=[ft.DataColumn(ft.Text(col, weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_900)) for col in columns],
            rows=[
                ft.DataRow(
                    cells=[ft.DataCell(ft.Text(str(cell), color=ft.Colors.WHITE70)) for cell in row]
                ) for row in rows
            ],
            bgcolor=ft.Colors.BLUE_GREY_800,
            border_radius=8,
            heading_row_color=ft.Colors.BLUE_100,
            heading_text_style=ft.TextStyle(weight=ft.FontWeight.BOLD),
            data_row_color={"even": ft.Colors.BLUE_GREY_900, "odd": ft.Colors.BLUE_GREY_800},
            show_checkbox_column=False,
        )
    elif isinstance(result, list) and result and isinstance(result[0], dict):
        cols_set = []
        for row in result:
            for k in row.keys():
                if k not in cols_set:
                    cols_set.append(k)
        columns = cols_set
        rows = [[row.get(col, "") for col in columns] for row in result]
        return ft.DataTable(
            columns=[ft.DataColumn(ft.Text(str(col), weight=ft.FontWeight.BOLD, color=ft.Colors.BLUE_900)) for col in columns],
            rows=[
                ft.DataRow(
                    cells=[ft.DataCell(ft.Text(str(cell), color=ft.Colors.WHITE70)) for cell in row]
                ) for row in rows
            ],
            bgcolor=ft.Colors.BLUE_GREY_800,
            border_radius=8,
            heading_row_color=ft.Colors.BLUE_100,
            heading_text_style=ft.TextStyle(weight=ft.FontWeight.BOLD),
            data_row_color={"even": ft.Colors.BLUE_GREY_900, "odd": ft.Colors.BLUE_GREY_800},
            show_checkbox_column=False,
        )
    else:
        return ft.Text(str(result), selectable=True)

def main(page: ft.Page):
    page.title = "DB IDE - Flet"
    page.theme_mode = ft.ThemeMode.DARK
    connection = {
        "connected": False,
        "dbm": None,
        "mongo_client": None,
        "selected_collection": None
    }

    # UI Elements
    db_type = ft.Dropdown(
        options=[
            ft.dropdown.Option("postgres"),
            ft.dropdown.Option("mysql"),
            ft.dropdown.Option("mongodb"),
            ft.dropdown.Option("supabase"),
        ],
        value="postgres",
        label="Tipo de DB",
        width=140
    )

    host = ft.TextField(label="Host", value="localhost", width=140)
    port = ft.TextField(label="Port", value="5432", width=80)
    user = ft.TextField(label="User", value="postgres", width=120)
    password = ft.TextField(label="Password", password=True, width=140)
    supabase_url = ft.TextField(label="Supabase URL", width=300, disabled=True)
    supabase_key = ft.TextField(label="Supabase Key", password=True, width=300, disabled=True)

    status_text = ft.Text("No conectado.", color=ft.Colors.RED)
    db_dropdown = ft.Dropdown(label="Base de datos", options=[], width=200, disabled=True)
    collection_dropdown = ft.Dropdown(label="Colección", options=[], width=200, disabled=True)
    connect_btn = ft.ElevatedButton("Conectar", disabled=False)
    disconnect_btn = ft.ElevatedButton("Desconectar", disabled=True)
    refresh_btn = ft.ElevatedButton("Refrescar Bases", disabled=True)
    create_db_field = ft.TextField(label="Nueva base de datos", width=180, disabled=True)
    create_db_btn = ft.ElevatedButton("Crear Base de datos", disabled=True)
    create_collection_field = ft.TextField(label="Nueva colección", width=180, disabled=True)
    create_collection_btn = ft.ElevatedButton("Crear Colección", disabled=True)
    show_tables_btn = ft.ElevatedButton("Ver Tablas/Colecciones", disabled=True)
    tables_area = ft.Column([], scroll="auto", expand=True)
    query_field = ft.TextField(label="Consulta SQL / JSON (Mongo)", multiline=True, min_lines=4, disabled=True, width=500)
    run_btn = ft.ElevatedButton("Ejecutar Consulta", on_click=lambda e: None, disabled=True)
    result_area = ft.Container(
        content=ft.Text("Resultados aparecerán aquí", selectable=True),
        bgcolor=ft.Colors.BLUE_GREY_900,
        border_radius=8,
        padding=10,
        expand=True
    )

    # Event Handlers
    def on_db_type_change(e):
        if db_type.value == "postgres":
            port.value = "5432"
            user.value = "postgres"
            host.disabled = False
            port.disabled = False
            user.disabled = False
            password.disabled = False
            supabase_url.disabled = True
            supabase_key.disabled = True
        elif db_type.value == "mysql":
            port.value = "3306"
            user.value = "root"
            host.disabled = False
            port.disabled = False
            user.disabled = False
            password.disabled = False
            supabase_url.disabled = True
            supabase_key.disabled = True
        elif db_type.value == "mongodb":
            port.value = "27017"
            user.value = ""
            host.disabled = False
            port.disabled = False
            user.disabled = False
            password.disabled = False
            supabase_url.disabled = True
            supabase_key.disabled = True
        elif db_type.value == "supabase":
            host.disabled = True
            port.disabled = True
            user.disabled = True
            password.disabled = True
            supabase_url.disabled = False
            supabase_key.disabled = False
        db_dropdown.options = []
        db_dropdown.value = None
        db_dropdown.disabled = True
        collection_dropdown.options = []
        collection_dropdown.value = None
        collection_dropdown.disabled = True
        refresh_btn.disabled = True
        create_db_field.disabled = True
        create_db_btn.disabled = True
        create_collection_field.disabled = True
        create_collection_btn.disabled = True
        show_tables_btn.disabled = True
        query_field.disabled = True
        run_btn.disabled = True
        disconnect_btn.disabled = True
        status_text.value = "No conectado."
        status_text.color = ft.Colors.RED
        page.update()

    db_type.on_change = on_db_type_change

    def connect_db(e):
        try:
            if db_type.value == "supabase":
                dbm = DBManager(
                    db_type.value,
                    None, None, None, None,
                    supabase_url=supabase_url.value,
                    supabase_key=supabase_key.value
                )
                dbs = dbm.list_databases()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                connection["connected"] = True
                connection["dbm"] = dbm
                connection["mongo_client"] = None
                db_dropdown.disabled = False
                refresh_btn.disabled = False
                show_tables_btn.disabled = False
                query_field.disabled = False
                run_btn.disabled = False
                disconnect_btn.disabled = False
                status_text.value = "Conectado a Supabase correctamente."
                status_text.color = ft.Colors.GREEN
            elif db_type.value == "mongodb":
                if not HAVE_PYMONGO:
                    raise Exception("pymongo no está instalado. Ejecuta: pip install pymongo")
                host_str = host.value.strip() or "localhost"
                port_int = int(port.value.strip()) if port.value.strip() else 27017
                if user.value.strip():
                    uri = f"mongodb://{user.value}:{password.value}@{host_str}:{port_int}"
                else:
                    uri = f"mongodb://{host_str}:{port_int}"
                client = MongoClient(uri, serverSelectionTimeoutMS=5000)
                client.admin.command("ping")
                dbs = client.list_database_names()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                db_dropdown.disabled = False
                refresh_btn.disabled = False
                create_db_field.disabled = False
                create_db_btn.disabled = False
                create_collection_field.disabled = True
                create_collection_btn.disabled = True
                show_tables_btn.disabled = False
                query_field.disabled = False
                run_btn.disabled = False
                disconnect_btn.disabled = False
                status_text.value = "Conectado a MongoDB correctamente."
                status_text.color = ft.Colors.GREEN
                connection["mongo_client"] = client
                connection["dbm"] = None
            else:
                dbm = DBManager(db_type.value, host.value, int(port.value), user.value, password.value)
                dbs = dbm.list_databases()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                connection["connected"] = True
                connection["dbm"] = dbm
                connection["mongo_client"] = None
                db_dropdown.disabled = False
                refresh_btn.disabled = False
                create_db_field.disabled = False
                create_db_btn.disabled = False
                show_tables_btn.disabled = False
                query_field.disabled = False
                run_btn.disabled = False
                disconnect_btn.disabled = False
                status_text.value = "Conectado correctamente."
                status_text.color = ft.Colors.GREEN
        except Exception as ex:
            connection["connected"] = False
            connection["dbm"] = None
            connection["mongo_client"] = None
            db_dropdown.options = []
            db_dropdown.disabled = True
            collection_dropdown.options = []
            collection_dropdown.disabled = True
            refresh_btn.disabled = True
            create_db_field.disabled = True
            create_db_btn.disabled = True
            create_collection_field.disabled = True
            create_collection_btn.disabled = True
            show_tables_btn.disabled = True
            query_field.disabled = True
            run_btn.disabled = True
            disconnect_btn.disabled = True
            status_text.value = f"Error: {ex}"
            status_text.color = ft.Colors.RED
        page.update()

    connect_btn.on_click = connect_db

    def disconnect_db(e):
        try:
            if connection.get("mongo_client"):
                connection["mongo_client"].close()
            elif connection.get("dbm"):
                connection["dbm"].close()
        except Exception:
            pass
        finally:
            connection["connected"] = False
            connection["dbm"] = None
            connection["mongo_client"] = None
            connection["selected_collection"] = None
            db_dropdown.options = []
            db_dropdown.disabled = True
            db_dropdown.value = None
            collection_dropdown.options = []
            collection_dropdown.disabled = True
            collection_dropdown.value = None
            refresh_btn.disabled = True
            create_db_field.disabled = True
            create_db_btn.disabled = True
            create_collection_field.disabled = True
            create_collection_btn.disabled = True
            show_tables_btn.disabled = True
            query_field.disabled = True
            run_btn.disabled = True
            disconnect_btn.disabled = True
            status_text.value = "Desconectado."
            status_text.color = ft.Colors.RED
            tables_area.controls.clear()
            result_area.content = ft.Text("Resultados aparecerán aquí", selectable=True)
            page.update()

    disconnect_btn.on_click = disconnect_db

    def refresh_db_list(e=None):
        try:
            if db_type.value == "mongodb" and connection.get("mongo_client"):
                dbs = connection["mongo_client"].list_database_names()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                status_text.value = f"Se encontraron {len(dbs)} bases en MongoDB."
                status_text.color = ft.Colors.GREEN
            elif db_type.value == "supabase" and connection.get("dbm"):
                dbs = connection["dbm"].list_databases()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                status_text.value = f"Se encontraron {len(dbs)} bases en Supabase."
                status_text.color = ft.Colors.GREEN
            elif connection.get("dbm"):
                dbs = connection["dbm"].list_databases()
                db_dropdown.options = [ft.dropdown.Option(db) for db in dbs]
                status_text.value = f"Se encontraron {len(dbs)} bases."
                status_text.color = ft.Colors.GREEN
        except Exception as ex:
            status_text.value = f"Error al refrescar: {ex}"
            status_text.color = ft.Colors.RED
        page.update()

    refresh_btn.on_click = refresh_db_list

    def create_database(e):
        try:
            name = create_db_field.value.strip()
            if not name:
                return
            if db_type.value == "mongodb" and connection.get("mongo_client"):
                db = connection["mongo_client"][name]
                if "_init" not in db.list_collection_names():
                    db.create_collection("_init")
                status_text.value = f"Base de datos '{name}' creada en MongoDB."
                status_text.color = ft.Colors.GREEN
                create_db_field.value = ""
                refresh_db_list()
            elif db_type.value == "supabase":
                status_text.value = "No se puede crear una base de datos en Supabase desde el cliente."
                status_text.color = ft.Colors.RED
            elif connection.get("dbm"):
                connection["dbm"].create_database(name)
                status_text.value = f"Base de datos '{name}' creada."
                status_text.color = ft.Colors.GREEN
                create_db_field.value = ""
                refresh_db_list()
        except Exception as ex:
            status_text.value = f"Error al crear base: {ex}"
            status_text.color = ft.Colors.RED
        page.update()

    create_db_btn.on_click = create_database

    def create_collection(e):
        try:
            if not db_dropdown.value:
                status_text.value = "Seleccione una base de datos."
                status_text.color = ft.Colors.RED
                page.update()
                return
            collection_name = create_collection_field.value.strip()
            if not collection_name:
                status_text.value = "Ingrese un nombre para la colección."
                status_text.color = ft.Colors.RED
                page.update()
                return
            db = connection["mongo_client"][db_dropdown.value]
            db.create_collection(collection_name)
            status_text.value = f"Colección '{collection_name}' creada correctamente."
            status_text.color = ft.Colors.GREEN
            create_collection_field.value = ""
            cols = db.list_collection_names()
            collection_dropdown.options = [ft.dropdown.Option(c) for c in cols]
            collection_dropdown.disabled = False if cols else True
            page.update()
        except Exception as ex:
            status_text.value = f"Error al crear colección: {ex}"
            status_text.color = ft.Colors.RED
            page.update()

    create_collection_btn.on_click = create_collection

    def on_db_selected(e):
        try:
            collection_dropdown.options = []
            collection_dropdown.value = None
            collection_dropdown.disabled = True
            tables_area.controls.clear()
            page.update()
            if db_type.value == "mongodb" and connection.get("mongo_client") and db_dropdown.value:
                db = connection["mongo_client"][db_dropdown.value]
                cols = db.list_collection_names()
                collection_dropdown.options = [ft.dropdown.Option(c) for c in cols]
                collection_dropdown.disabled = False if cols else True
                create_collection_field.disabled = False
                create_collection_btn.disabled = False
                status_text.value = f"Se encontraron {len(cols)} colecciones en '{db_dropdown.value}'."
                status_text.color = ft.Colors.GREEN
            page.update()
        except Exception as ex:
            status_text.value = f"Error seleccionando DB: {ex}"
            status_text.color = ft.Colors.RED
            page.update()

    db_dropdown.on_change = on_db_selected

    def show_tables(e):
        tables_area.controls.clear()
        try:
            if db_type.value == "mongodb" and connection.get("mongo_client") and db_dropdown.value:
                db = connection["mongo_client"][db_dropdown.value]
                cols = db.list_collection_names()
                blocks = []
                for i, coll in enumerate(cols):
                    sample_docs = list(db[coll].find().limit(5))
                    if sample_docs:
                        keys = []
                        for d in sample_docs:
                            for k in d.keys():
                                if k not in keys:
                                    keys.append(k)
                    else:
                        keys = ["(vacía)"]
                    color = ft.Colors.BLUE_700 if i % 2 == 0 else ft.Colors.GREEN_700
                    block = render_table_block(coll, keys, color=color)
                    blocks.append(block)
                if blocks:
                    tables_area.controls.append(ft.Row(blocks, scroll="auto", spacing=16, expand=True))
                else:
                    tables_area.controls.append(ft.Text("No hay colecciones.", color=ft.Colors.WHITE70))
            elif db_type.value == "supabase" and connection.get("dbm") and db_dropdown.value:
                tables = connection["dbm"].list_tables()
                blocks = []
                for i, table_info in enumerate(tables):
                    table_name = table_info if isinstance(table_info, str) else table_info.get('table_name', 'Desconocido')
                    columns = connection["dbm"].get_table_columns(table_name)
                    color = ft.Colors.BLUE_700 if i % 2 == 0 else ft.Colors.GREEN_700
                    block = render_table_block(table_name, columns, color=color)
                    blocks.append(block)
                if blocks:
                    tables_area.controls.append(ft.Row(blocks, scroll="auto", spacing=16, expand=True))
                else:
                    tables_area.controls.append(ft.Text("No hay tablas.", color=ft.Colors.WHITE70))
            elif connection.get("dbm") and db_dropdown.value:
                dbm = DBManager(
                    db_type.value, host.value, int(port.value), user.value, password.value, dbname=db_dropdown.value
                )
                tables = dbm.list_tables()
                blocks = []
                for i, table in enumerate(tables):
                    columns = dbm.get_table_columns(table)
                    color = ft.Colors.BLUE_700 if i % 2 == 0 else ft.Colors.GREEN_700
                    block = render_table_block(table, columns, color=color)
                    blocks.append(block)
                if blocks:
                    tables_area.controls.append(ft.Row(blocks, scroll="auto", spacing=16, expand=True))
                else:
                    tables_area.controls.append(ft.Text("No hay tablas.", color=ft.Colors.WHITE70))
        except Exception as ex:
            tables_area.controls.append(ft.Text(f"Error mostrando tablas/colecciones: {ex}", color=ft.Colors.RED))
        page.update()

    show_tables_btn.on_click = show_tables

    def run_query(e):
        try:
            if db_type.value == "mongodb" and connection.get("mongo_client"):
                if not db_dropdown.value:
                    result_area.content = ft.Text("Seleccione una base de datos.", color=ft.Colors.RED)
                    page.update()
                    return
                if not collection_dropdown.value:
                    result_area.content = ft.Text("Seleccione una colección.", color=ft.Colors.RED)
                    page.update()
                    return
                db = connection["mongo_client"][db_dropdown.value]
                coll = db[collection_dropdown.value]
                q_text = query_field.value.strip()
                filter_doc = {}
                if q_text:
                    try:
                        filter_doc = json.loads(q_text)
                    except Exception:
                        filter_doc = {"$text": {"$search": q_text}}
                cursor = coll.find(filter_doc).limit(200)
                docs = []
                for d in cursor:
                    for k, v in list(d.items()):
                        if isinstance(v, ObjectId):
                            d[k] = str(v)
                        elif not isinstance(v, (str, int, float, bool, type(None))):
                            d[k] = str(v)
                    docs.append(d)
                result_area.content = render_query_result_grid(docs)
                page.update()
            elif db_type.value == "supabase" and connection.get("dbm") and db_dropdown.value:
                dbm = connection["dbm"]
                res = dbm.execute_query(query_field.value)
                result_area.content = render_query_result_grid(res)
                page.update()
            elif connection.get("dbm") and db_dropdown.value:
                dbm = DBManager(
                    db_type.value, host.value, int(port.value), user.value, password.value, dbname=db_dropdown.value
                )
                res = dbm.execute_query(query_field.value)
                result_area.content = render_query_result_grid(res)
                page.update()
            else:
                result_area.content = ft.Text("No hay conexión activa.", color=ft.Colors.RED)
                page.update()
        except Exception as ex:
            result_area.content = ft.Text(f"Error: {ex}", color=ft.Colors.RED)
            page.update()

    run_btn.on_click = run_query

    # Layout
    layout = ft.Column([
        ft.Row([db_type, host, port, user, password, supabase_url, supabase_key, connect_btn, disconnect_btn]),
        status_text,
        ft.Row([
            refresh_btn,
            db_dropdown,
            collection_dropdown,
            create_db_field,
            create_db_btn,
            create_collection_field,
            create_collection_btn,
            show_tables_btn
        ]),
        tables_area,
        query_field,
        run_btn,
        result_area
    ], scroll="always")

    page.add(
        ft.Container(
            layout,
            padding=20,
            bgcolor=ft.Colors.BLUE_GREY_900,
            border_radius=8,
            expand=True,
        )
    )

ft.app(target=main)
