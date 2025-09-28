# app/tools/schema_tool.py
from sqlalchemy import create_engine, inspect
from app.config import settings

def list_tables() -> list[str]:
    """
    Returns an exact list of tables from the connected database.
    This avoids 'counting by RAG' and ensures correctness for meta questions.
    """
    print(f"DEBUG: Attempting to connect to: {settings.DATABASE_URL}")
    print(f"DEBUG: DB_HOST={settings.DB_HOST}, DB_PORT={settings.DB_PORT}, DB_NAME={settings.DB_NAME}")
    
    engine = create_engine(settings.DATABASE_URL, future=True)
    try:
        insp = inspect(engine)
        tables = sorted(insp.get_table_names())
        print(f"DEBUG: Successfully found {len(tables)} tables: {tables}")
        return tables
    except Exception as e:
        print(f"Error listing tables: {e}")
        print(f"Exception type: {type(e)}")
        return []
    finally:
        engine.dispose()
