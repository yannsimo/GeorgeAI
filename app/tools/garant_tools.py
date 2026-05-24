"""
Garant Tools — Gestion des garants (VISALE ou personne physique)
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


async def create_garant_tool(
    locataire_id: int,
    type_garant: str,
    # Champs VISALE
    visale_numero: Optional[str] = None,
    visale_date_validite: Optional[str] = None,
    # Champs personne physique
    nom: Optional[str] = None,
    prenom: Optional[str] = None,
    telephone: Optional[str] = None,
    email: Optional[str] = None,
    adresse: Optional[str] = None,
    date_naissance: Optional[str] = None,
    lien_avec_locataire: Optional[str] = None,
    revenus_mensuels: Optional[float] = None,
    context: Dict = None,
) -> Dict[str, Any]:
    """
    Crée ou met à jour le garant d'un locataire.
    type_garant : 'visale' ou 'personne_physique'
    Si un garant existe déjà pour ce locataire, il est mis à jour.
    """
    from datetime import datetime
    from app.database import SessionLocal
    from app.models import Garant, Locataire, TypeGarant

    bailleur_id = context.get("bailleur_id") if context else None

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        if locataire.bailleur_id != bailleur_id:
            return {"success": False, "error": "Ce locataire n'appartient pas à votre compte"}

        # Valider le type
        type_garant_lower = type_garant.lower().strip()
        if type_garant_lower not in ("visale", "personne_physique"):
            return {"success": False, "error": "type_garant doit être 'visale' ou 'personne_physique'"}

        type_enum = TypeGarant.VISALE if type_garant_lower == "visale" else TypeGarant.PERSONNE_PHYSIQUE

        # Parser les dates
        def parse_date(s):
            if not s:
                return None
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    return datetime.strptime(s, fmt)
                except ValueError:
                    continue
            return None

        # Mettre à jour si garant existant, sinon créer
        garant = locataire.garant
        if garant:
            garant.type = type_enum
        else:
            garant = Garant(locataire_id=locataire_id, type=type_enum)
            db.add(garant)

        # Champs VISALE
        garant.visale_numero = visale_numero
        garant.visale_date_validite = parse_date(visale_date_validite)

        # Champs personne physique
        garant.nom = nom.upper() if nom else None
        garant.prenom = prenom.capitalize() if prenom else None
        garant.telephone = telephone
        garant.email = email
        garant.adresse = adresse
        garant.date_naissance = parse_date(date_naissance)
        garant.lien_avec_locataire = lien_avec_locataire
        garant.revenus_mensuels = revenus_mensuels

        db.commit()
        db.refresh(garant)

        label = "VISALE" if type_enum == TypeGarant.VISALE else f"{prenom or ''} {nom or ''}".strip()
        return {
            "success": True,
            "garant_id": garant.id,
            "type": type_garant_lower,
            "locataire": f"{locataire.prenom} {locataire.nom}",
            "message": f"Garant '{label}' enregistré pour {locataire.prenom} {locataire.nom}",
        }

    except Exception as e:
        db.rollback()
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def get_garant_tool(
    locataire_id: int,
    context: Dict = None,
) -> Dict[str, Any]:
    """Retourne les informations du garant d'un locataire."""
    from app.database import SessionLocal
    from app.models import Locataire, TypeGarant

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        garant = locataire.garant
        if not garant:
            return {
                "success": True,
                "has_garant": False,
                "message": f"{locataire.prenom} {locataire.nom} n'a pas de garant enregistré",
            }

        data = {
            "success": True,
            "has_garant": True,
            "garant_id": garant.id,
            "type": garant.type.value,
            "locataire": f"{locataire.prenom} {locataire.nom}",
        }

        if garant.type == TypeGarant.VISALE:
            data["visale_numero"] = garant.visale_numero
            data["visale_date_validite"] = garant.visale_date_validite.strftime("%d/%m/%Y") if garant.visale_date_validite else None
        else:
            data["nom"] = garant.nom
            data["prenom"] = garant.prenom
            data["telephone"] = garant.telephone
            data["email"] = garant.email
            data["adresse"] = garant.adresse
            data["lien_avec_locataire"] = garant.lien_avec_locataire
            data["revenus_mensuels"] = garant.revenus_mensuels
            data["date_naissance"] = garant.date_naissance.strftime("%d/%m/%Y") if garant.date_naissance else None

        return data

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()
