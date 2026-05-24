"""
Locataire Tools — Actions disponibles pour les locataires via WhatsApp
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

NOMS_MOIS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


async def get_my_payment_status_tool(context: Dict = None) -> Dict[str, Any]:
    """
    Retourne le statut de paiement du locataire pour le mois en cours
    et un historique des 5 derniers mois.
    """
    from datetime import datetime
    from app.database import SessionLocal
    from app.models import Paiement, StatutPaiement

    locataire_id = context.get("locataire_id") if context else None
    if not locataire_id:
        return {"success": False, "error": "locataire_id manquant"}

    now = datetime.now()
    db = SessionLocal()
    try:
        # Mois en cours
        paiement_mois = db.query(Paiement).filter(
            Paiement.locataire_id == locataire_id,
            Paiement.mois == now.month,
            Paiement.annee == now.year,
        ).first()

        # Historique (5 derniers mois)
        historique = (
            db.query(Paiement)
            .filter(Paiement.locataire_id == locataire_id)
            .order_by(Paiement.annee.desc(), Paiement.mois.desc())
            .limit(5)
            .all()
        )

        statut_labels = {
            "PAYE": "✅ Payé",
            "IMPAYE": "❌ Impayé",
            "PARTIEL": "⚠️ Partiel",
            "EN_ATTENTE": "⏳ En attente",
        }

        return {
            "mois_actuel": {
                "mois": NOMS_MOIS[now.month - 1],
                "annee": now.year,
                "statut": statut_labels.get(paiement_mois.statut.value, paiement_mois.statut.value) if paiement_mois else "❌ Aucun enregistrement",
                "montant_du": paiement_mois.montant_du if paiement_mois else None,
                "montant_paye": paiement_mois.montant_paye if paiement_mois else None,
                "date_paiement": paiement_mois.date_paiement.strftime("%d/%m/%Y") if paiement_mois and paiement_mois.date_paiement else None,
            },
            "historique": [
                {
                    "mois": NOMS_MOIS[p.mois - 1],
                    "annee": p.annee,
                    "statut": statut_labels.get(p.statut.value, p.statut.value),
                    "montant_du": p.montant_du,
                    "montant_paye": p.montant_paye,
                }
                for p in historique
            ],
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def send_my_receipt_tool(context: Dict = None) -> Dict[str, Any]:
    """
    Envoie la quittance du dernier loyer payé à l'adresse email du locataire.
    """
    from app.database import SessionLocal
    from app.models import Paiement, StatutPaiement
    from app.services.email_service import EmailService

    locataire_id = context.get("locataire_id") if context else None
    if not locataire_id:
        return {"success": False, "error": "locataire_id manquant"}

    db = SessionLocal()
    try:
        # Dernier paiement confirmé
        paiement = (
            db.query(Paiement)
            .filter(
                Paiement.locataire_id == locataire_id,
                Paiement.statut == StatutPaiement.PAYE,
            )
            .order_by(Paiement.annee.desc(), Paiement.mois.desc())
            .first()
        )

        if not paiement:
            return {
                "success": False,
                "error": "Aucun paiement confirmé trouvé pour ce locataire.",
            }

        locataire = paiement.locataire
        if not locataire.email:
            return {
                "success": False,
                "error": "Aucune adresse email enregistrée. Contactez votre bailleur.",
            }

        bailleur = locataire.bailleur
        paiement_data = {
            "locataire": f"{locataire.prenom} {locataire.nom}",
            "montant": paiement.montant_paye,
            "mois": NOMS_MOIS[paiement.mois - 1],
            "annee": paiement.annee,
            "adresse": locataire.adresse,
            "signature_path": bailleur.signature_path if bailleur else None,
        }

        email_service = EmailService()
        result = email_service.send_receipt(locataire.email, paiement_data)

        return {
            "success": result.get("success", False),
            "to": locataire.email,
            "mois": NOMS_MOIS[paiement.mois - 1],
            "annee": paiement.annee,
            "message": (
                f"Quittance de {NOMS_MOIS[paiement.mois - 1]} {paiement.annee} envoyée à {locataire.email}"
                if result.get("success")
                else result.get("message", "Erreur d'envoi")
            ),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def notify_payment_made_tool(
    montant: float,
    date_virement: Optional[str] = None,
    context: Dict = None,
) -> Dict[str, Any]:
    """
    Notifie le bailleur que le locataire déclare avoir effectué son paiement.
    Si une photo a été envoyée (media_url dans le contexte), elle est mentionnée.
    """
    from app.database import SessionLocal
    from app.models import Locataire
    from app.services.whatsapp_service import WhatsAppService

    locataire_id = context.get("locataire_id") if context else None
    media_url = context.get("media_url") if context else None

    if not locataire_id:
        return {"success": False, "error": "locataire_id manquant"}

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire or not locataire.bailleur:
            return {"success": False, "error": "Impossible de notifier le bailleur"}

        bailleur = locataire.bailleur

        msg = (
            f"💰 *Déclaration de paiement*\n\n"
            f"Locataire : {locataire.prenom} {locataire.nom}\n"
            f"Logement : {locataire.appartement or locataire.adresse}\n"
            f"Montant déclaré : *{montant:.0f}€*\n"
        )
        if date_virement:
            msg += f"Date du virement : {date_virement}\n"
        if media_url:
            msg += f"\n📎 Un justificatif a été envoyé par le locataire.\n"
        msg += (
            f"\n⚠️ À vérifier sur votre compte bancaire.\n\n"
            f"— *George* 🤖"
        )

        whatsapp = WhatsAppService()
        whatsapp.send_message(bailleur.telephone, msg)

        return {
            "success": True,
            "notifie": bailleur.telephone,
            "message": f"Votre bailleur a été notifié de votre paiement de {montant:.0f}€.",
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()
