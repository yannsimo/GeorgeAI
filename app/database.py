"""
Configuration de la base de données
"""
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator
from urllib.parse import urlparse, quote, urlunparse
from app.config import settings
from app.models import Base


def _fix_db_url(url: str) -> str:
    """Encode les caractères spéciaux dans le mot de passe de l'URL."""
    parsed = urlparse(url)
    if parsed.password:
        encoded_password = quote(parsed.password, safe="")
        netloc = f"{parsed.username}:{encoded_password}@{parsed.hostname}"
        if parsed.port:
            netloc += f":{parsed.port}"
        parsed = parsed._replace(netloc=netloc)
    return urlunparse(parsed)


# Créer l'engine SQLAlchemy
engine = create_engine(
    _fix_db_url(settings.DATABASE_URL),
    pool_pre_ping=True,
    echo=settings.DEBUG
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependency pour obtenir une session de base de données"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialise la base de données en créant toutes les tables"""
    Base.metadata.create_all(bind=engine)
    _apply_migrations()
    print("OK Base de donnees initialisee")


def _apply_migrations() -> None:
    """Applique les migrations manuelles (colonnes ajoutées après la création initiale)"""
    from sqlalchemy import text

    migrations = [
        # ── Bailleur ───────────────────────────────────────────────────────────
        "ALTER TABLE bailleurs ADD COLUMN IF NOT EXISTS signature_path VARCHAR(255)",
        "ALTER TABLE bailleurs ADD COLUMN IF NOT EXISTS signature_data BYTEA",
        "ALTER TABLE bailleurs ADD COLUMN IF NOT EXISTS contrat_template_text TEXT",
        "ALTER TABLE bailleurs ADD COLUMN IF NOT EXISTS contrat_template_path VARCHAR(255)",
        # ── Locataire — champs legacy conservés ───────────────────────────────
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS contrat_path VARCHAR(500)",
        # ── Locataire — champs future-ready (v3) ──────────────────────────────
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS date_naissance TIMESTAMP",
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS nationalite VARCHAR(50)",
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS profession VARCHAR(100)",
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS employeur VARCHAR(100)",
        "ALTER TABLE locataires ADD COLUMN IF NOT EXISTS revenus_mensuels FLOAT",
        # ── Appartement — champs future-ready (v3) ────────────────────────────
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS dpe VARCHAR(1)",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS annee_construction INTEGER",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS nb_pieces INTEGER",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS etage INTEGER",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS chauffage VARCHAR(50)",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS parking BOOLEAN",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS cave BOOLEAN",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS ascenseur BOOLEAN",
        "ALTER TABLE appartements ADD COLUMN IF NOT EXISTS charges_type VARCHAR(20)",
    ]

    with engine.connect() as conn:
        for sql in migrations:
            try:
                conn.execute(text(sql))
                conn.commit()
            except Exception:
                conn.rollback()


def drop_db() -> None:
    """Supprime toutes les tables"""
    Base.metadata.drop_all(bind=engine)
    print("ATTENTION: Toutes les tables ont ete supprimees")