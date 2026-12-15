from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker


DATABASE_NAME = "AI_Wardrobe"

connection_url = URL.create(
    "mssql+pyodbc",
    host=r"localhost\SQLEXPRESS",
    database=DATABASE_NAME,
    query={
        "driver": "ODBC Driver 18 for SQL Server",
        "trusted_connection": "yes",
        "TrustServerCertificate": "yes",
    },
)

master_engine = create_engine(connection_url.set(database="master"))
with master_engine.connect().execution_options(
    isolation_level="AUTOCOMMIT"
) as connection:
    connection.execute(
        text(
            "IF DB_ID(:database_name) IS NULL "
            "EXEC('CREATE DATABASE [AI_Wardrobe]')"
        ),
        {"database_name": DATABASE_NAME},
    )
master_engine.dispose()

engine = create_engine(connection_url, echo=False)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()