from ...registry import migration_registry, schema_registry
from .latest import SILA_PROPERTY
from .migrate import MIGRATORS

for schema_version, migrator in MIGRATORS.items():
    migration_registry.register_migrator(
        "SILA_PROPERTY",
        schema_version,
        migrator,
    )

schema_registry.register("SILA_PROPERTY", SILA_PROPERTY)
