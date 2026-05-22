import os
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:  # pragma: no cover - handled at runtime
    psycopg = None
    dict_row = None

DEFAULT_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://massomics:massomics@localhost:5432/massomics_desktop",
)


@dataclass(slots=True)
class Project:
    id: int
    title: str
    csv_file_path: str
    lipid_families: str | None = None
    biological_materials: str | None = None
    sample_names: str | None = None
    experimental_groups: str | None = None
    boundaries: str | None = None
    data_matrix: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ProjectRepository:
    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or DEFAULT_DATABASE_URL

    def _database_unavailable_message(self) -> str:
        parsed = urlparse(self.database_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or 5432
        database = parsed.path.lstrip("/") or "massomics_desktop"
        return (
            f"PostgreSQL is not available at {host}:{port} for database '{database}'. "
            "Start the database with `docker compose up -d` or set DATABASE_URL "
            "to a running PostgreSQL instance."
        )

    def _connect(self):
        if psycopg is None:
            raise RuntimeError(
                "PostgreSQL support requires psycopg. Run `uv sync` to install project dependencies."
            )

        try:
            return psycopg.connect(self.database_url, row_factory=dict_row)
        except psycopg.Error as ex:
            raise RuntimeError(self._database_unavailable_message()) from ex

    def ensure_schema(self) -> None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS app_users (
                    id BIGSERIAL PRIMARY KEY,
                    external_id TEXT NOT NULL UNIQUE,
                    email TEXT,
                    display_name TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    id BIGSERIAL PRIMARY KEY,
                    user_id BIGINT NOT NULL REFERENCES app_users(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    csv_file_path TEXT NOT NULL,
                    lipid_families TEXT,
                    biological_materials TEXT,
                    sample_names TEXT,
                    experimental_groups TEXT,
                    boundaries TEXT,
                    data_matrix TEXT,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
                """
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS lipid_families TEXT"
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS biological_materials TEXT"
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS sample_names TEXT"
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS experimental_groups TEXT"
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS boundaries TEXT"
            )
            cur.execute(
                "ALTER TABLE projects ADD COLUMN IF NOT EXISTS data_matrix TEXT"
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_projects_user_id
                ON projects(user_id)
                """
            )
            conn.commit()

    def _ensure_user(self, external_id: str, email: str, display_name: str) -> int:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO app_users (external_id, email, display_name)
                VALUES (%s, %s, %s)
                ON CONFLICT (external_id)
                DO UPDATE SET
                    email = EXCLUDED.email,
                    display_name = EXCLUDED.display_name,
                    updated_at = NOW()
                RETURNING id
                """,
                (external_id, email, display_name),
            )
            user_id = cur.fetchone()["id"]
            conn.commit()
            return user_id

    def list_projects(
        self, external_id: str, email: str, display_name: str
    ) -> list[Project]:
        self.ensure_schema()
        user_id = self._ensure_user(external_id, email, display_name)

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    id,
                    title,
                    csv_file_path,
                    lipid_families,
                    biological_materials,
                    sample_names,
                    experimental_groups,
                    boundaries,
                    data_matrix,
                    created_at,
                    updated_at
                FROM projects
                WHERE user_id = %s
                ORDER BY updated_at DESC, id DESC
                """,
                (user_id,),
            )
            rows = cur.fetchall()

        return [Project(**row) for row in rows]

    def create_project(
        self,
        external_id: str,
        email: str,
        display_name: str,
        title: str,
        csv_file_path: str,
        lipid_families: str,
        biological_materials: str,
        sample_names: str,
        experimental_groups: str,
        boundaries: str,
        data_matrix: str,
    ) -> Project:
        self.ensure_schema()
        user_id = self._ensure_user(external_id, email, display_name)

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO projects (
                    user_id,
                    title,
                    csv_file_path,
                    lipid_families,
                    biological_materials,
                    sample_names,
                    experimental_groups,
                    boundaries,
                    data_matrix
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING
                    id,
                    title,
                    csv_file_path,
                    lipid_families,
                    biological_materials,
                    sample_names,
                    experimental_groups,
                    boundaries,
                    data_matrix,
                    created_at,
                    updated_at
                """,
                (
                    user_id,
                    title,
                    csv_file_path,
                    lipid_families,
                    biological_materials,
                    sample_names,
                    experimental_groups,
                    boundaries,
                    data_matrix,
                ),
            )
            row = cur.fetchone()
            conn.commit()
            return Project(**row)

    def update_project_title(
        self,
        external_id: str,
        email: str,
        display_name: str,
        project_id: int,
        title: str,
    ) -> None:
        self.ensure_schema()
        user_id = self._ensure_user(external_id, email, display_name)

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE projects
                SET title = %s, updated_at = NOW()
                WHERE id = %s AND user_id = %s
                """,
                (title, project_id, user_id),
            )
            conn.commit()

    def delete_project(
        self,
        external_id: str,
        email: str,
        display_name: str,
        project_id: int,
    ) -> None:
        self.ensure_schema()
        user_id = self._ensure_user(external_id, email, display_name)

        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM projects WHERE id = %s AND user_id = %s",
                (project_id, user_id),
            )
            conn.commit()
