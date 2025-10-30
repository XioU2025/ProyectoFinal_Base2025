from supabase import create_client, Client
import psycopg2
#import mysql.connector

class DBManager:
    def __init__(self, db_type, host, port, user, password, dbname=None, supabase_url=None, supabase_key=None):
        self.db_type = db_type
        self.host = host
        self.port = port
        self.user = user
        self.password = password
        self.dbname = dbname
        self.supabase_url = supabase_url
        self.supabase_key = supabase_key
        self.supabase_client = None

    def connect(self):
        if self.db_type == "supabase":
            if not self.supabase_url or not self.supabase_key:
                raise Exception("URL y clave de Supabase son requeridas.")
            self.supabase_client = create_client(self.supabase_url, self.supabase_key)
            return self.supabase_client
        elif self.db_type == "postgres":
            conn = psycopg2.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                dbname=self.dbname or "postgres"
            )
            return conn
        elif self.db_type == "mysql":
            conn = mysql.connector.connect(
                host=self.host,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.dbname if self.dbname else None
            )
            return conn
        else:
            raise Exception("Tipo de base de datos no soportado")

    def list_databases(self):
        if self.db_type == "supabase":
            return ["Supabase"]
        else:
            conn = self.connect()
            cur = conn.cursor()
            if self.db_type == "postgres":
                cur.execute("SELECT datname FROM pg_database WHERE datistemplate = false;")
                dbs = [r[0] for r in cur.fetchall()]
            elif self.db_type == "mysql":
                cur.execute("SHOW DATABASES;")
                dbs = [r[0] for r in cur.fetchall()]
            cur.close()
            conn.close()
            return dbs

    def execute_query(self, query):
        if self.db_type == "supabase":
            try:
                # Ejecutar consulta en Supabase
                if query.strip().upper().startswith("SELECT"):
                    data = self.supabase_client.rpc('execute_select_query', {"query_text": query}).execute()
                    return data.data
                else:
                    raise Exception("Solo se permiten consultas SELECT en Supabase desde esta interfaz.")
            except Exception as e:
                raise Exception(f"Error al ejecutar consulta en Supabase: {e}")
        else:
            conn = self.connect()
            cur = conn.cursor()
            cur.execute(query)
            try:
                results = cur.fetchall()
            except:
                results = []
            conn.commit()
            cur.close()
            conn.close()
            return results

    def create_database(self, db_name):
        if self.db_type == "supabase":
            raise Exception("No se puede crear una base de datos en Supabase desde el cliente.")
        else:
            conn = self.connect()
            cur = conn.cursor()
            if self.db_type == "postgres":
                cur.execute(f'CREATE DATABASE "{db_name}";')
            elif self.db_type == "mysql":
                cur.execute(f"CREATE DATABASE `{db_name}`;")
            conn.commit()
            cur.close()
            conn.close()

    def list_tables(self):
        if self.db_type == "supabase":
            try:
                # Llamar a la función RPC show_tables
                response = self.supabase_client.rpc('show_tables').execute()
                if response.data:
                    return response.data
                else:
                    return []
            except Exception as e:
                raise Exception(f"Error al listar tablas en Supabase: {e}")
        else:
            conn = self.connect()
            cur = conn.cursor()
            if self.db_type == "postgres":
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema='public'
                    ORDER BY table_name;
                """)
                tables = [r[0] for r in cur.fetchall()]
            elif self.db_type == "mysql":
                cur.execute("SHOW TABLES;")
                tables = [r[0] for r in cur.fetchall()]
            cur.close()
            conn.close()
            return tables

    def get_table_columns(self, table_name):
        if self.db_type == "supabase":
            try:
                # Obtener una fila para ver las columnas
                data = self.supabase_client.table(table_name).select("*").limit(1).execute()
                if data.data:
                    return list(data.data[0].keys())
                else:
                    return []
            except Exception as e:
                raise Exception(f"Error al obtener columnas en Supabase: {e}")
        else:
            conn = self.connect()
            cur = conn.cursor()
            if self.db_type == "postgres":
                cur.execute("""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_name = %s
                    ORDER BY ordinal_position;
                """, (table_name,))
                columns = [f"{col} ({dtype})" for col, dtype in cur.fetchall()]
            elif self.db_type == "mysql":
                cur.execute(f"SHOW COLUMNS FROM `{table_name}`;")
                columns = [f"{row[0]} ({row[1]})" for row in cur.fetchall()]
            cur.close()
            conn.close()
            return columns
