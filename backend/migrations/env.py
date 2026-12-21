import os
from alembic import context
from sqlalchemy import URL, create_engine, pool
from app.core.database import Base
from app.modules.analytics import models as analytics_models
from app.modules.identity import models as identity_models

# Load models for candidate autogeneration. Migration snapshots are explicit DDL. Runtime queue tables are SQL-only;
# do not autogenerate/drop them from ORM metadata.
assert analytics_models.Store and identity_models.User
metadata = Base.metadata
url = URL.create("postgresql+psycopg", username="bizops_migrator",
                 password=os.environ.get("MIGRATION_DB_PASSWORD", ""),
                 host=os.environ.get("DB_HOST", "db"),
                 port=int(os.environ.get("DB_PORT", "5432")),
                 database=os.environ.get("DB_NAME", "bizops_dev"))


def include_name(name, type_, parent_names):
    if type_ == "schema":
        return name in {"business", "identity"}
    return True


if context.is_offline_mode():
    context.configure(url=url, target_metadata=metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"}, include_schemas=True, include_name=include_name)
    with context.begin_transaction():
        context.run_migrations()
else:
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=metadata, include_schemas=True, include_name=include_name)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()
