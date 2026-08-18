"""Sincronização leve de schema, no lugar de uma ferramenta de migração.

`Base.metadata.create_all` cria tabelas novas, mas nunca adiciona uma coluna
nova a uma tabela que já existe. Como o banco de produção pode já ter sido
criado por uma versão anterior do modelo, este módulo compara o que está no
banco com o que está declarado e emite os `ALTER TABLE ... ADD COLUMN` que
faltarem.

É deliberadamente conservador: só adiciona colunas. Não renomeia, não muda
tipo e não remove nada — se o schema divergir além disso, é hora de adotar
Alembic de verdade.
"""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

from app.database import Base

logger = logging.getLogger(__name__)


def _sql_type(engine: Engine, column) -> str:
    return column.type.compile(dialect=engine.dialect)


def sync_schema(engine: Engine) -> list[str]:
    """Adiciona colunas declaradas no modelo que ainda não existem no banco.

    Retorna a lista de alterações aplicadas (útil pra log no startup).
    """
    inspector = inspect(engine)
    tabelas_existentes = set(inspector.get_table_names())
    alteracoes: list[str] = []

    for tabela in Base.metadata.sorted_tables:
        if tabela.name not in tabelas_existentes:
            continue  # create_all cuida das tabelas novas

        colunas_no_banco = {c["name"] for c in inspector.get_columns(tabela.name)}
        for coluna in tabela.columns:
            if coluna.name in colunas_no_banco:
                continue
            if not coluna.nullable and coluna.default is None and coluna.server_default is None:
                # Adicionar NOT NULL sem default quebraria as linhas existentes.
                logger.warning(
                    "coluna %s.%s é NOT NULL sem default; adicione manualmente",
                    tabela.name,
                    coluna.name,
                )
                continue

            ddl = f'ALTER TABLE {tabela.name} ADD COLUMN {coluna.name} {_sql_type(engine, coluna)}'
            with engine.begin() as conn:
                conn.execute(text(ddl))
            alteracoes.append(f"{tabela.name}.{coluna.name}")
            logger.info("schema: coluna adicionada %s.%s", tabela.name, coluna.name)

    return alteracoes
