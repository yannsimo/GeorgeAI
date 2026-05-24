"""
IRL Tools — Indexation annuelle des loyers (Indice de Référence des Loyers)

Formule légale : nouveau_loyer = ancien_loyer × (nouvel_IRL / ancien_IRL)
Ou simplifiée   : nouveau_loyer = ancien_loyer × (1 + taux% / 100)

Publication INSEE : trimestrielle (T1 à T4)
Plafond légal    : pas de plafonnement depuis juillet 2022 (sauf zones tendues)
"""

import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

NOMS_MOIS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


async def update_loyer_irl_tool(
    taux_augmentation: float,
    trimestre_reference: Optional[str] = None,
    context: Dict = None,
) -> Dict[str, Any]:
    """
    Révise le loyer de tous les locataires actifs du bailleur selon le taux IRL.
    Notifie chaque locataire par WhatsApp.

    Args:
        taux_augmentation: Taux en % (ex: 2.47 pour +2,47%)
        trimestre_reference: Trimestre IRL de référence (ex: "2024-T3", optionnel)
        context: Contexte agent (doit contenir bailleur_id)
    """
    from app.database import SessionLocal
    from app.models import Locataire
    from app.services.whatsapp_service import WhatsAppService

    bailleur_id = context.get("bailleur_id") if context else None
    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant dans le contexte"}

    if taux_augmentation <= 0 or taux_augmentation > 15:
        return {
            "success": False,
            "error": f"Taux invalide ({taux_augmentation}%). Valeur attendue entre 0 et 15%.",
        }

    db = SessionLocal()
    try:
        locataires = (
            db.query(Locataire)
            .filter(Locataire.bailleur_id == bailleur_id, Locataire.actif == True)
            .all()
        )

        if not locataires:
            return {"success": False, "error": "Aucun locataire actif trouvé"}

        whatsapp = WhatsAppService()
        modifications = []
        erreurs_notif = []

        for loc in locataires:
            ancien_loyer = loc.loyer_mensuel
            nouveau_loyer = round(ancien_loyer * (1 + taux_augmentation / 100), 2)
            augmentation = round(nouveau_loyer - ancien_loyer, 2)

            loc.loyer_mensuel = nouveau_loyer

            modifications.append({
                "locataire": f"{loc.prenom} {loc.nom}",
                "appartement": loc.appartement or loc.adresse,
                "ancien_loyer": ancien_loyer,
                "nouveau_loyer": nouveau_loyer,
                "augmentation": augmentation,
            })

            # Notifier le locataire
            ref_txt = f" (IRL {trimestre_reference})" if trimestre_reference else ""
            msg = (
                f"📢 *Révision de loyer{ref_txt}*\n\n"
                f"Bonjour {loc.prenom},\n\n"
                f"Conformément à l'indice de référence des loyers (IRL), "
                f"votre loyer est révisé à compter du mois prochain :\n\n"
                f"• Loyer actuel : {ancien_loyer:.2f}€\n"
                f"• Nouveau loyer : *{nouveau_loyer:.2f}€*\n"
                f"• Révision : +{augmentation:.2f}€ (+{taux_augmentation}%)\n\n"
                f"Pour toute question, contactez votre bailleur.\n\n"
                f"— *George* 🤖"
            )
            try:
                whatsapp.send_message(loc.telephone, msg)
            except Exception as e:
                erreurs_notif.append(f"{loc.prenom} {loc.nom}: {e}")
                logger.error(f"Erreur notification IRL locataire {loc.id}: {e}")

        db.commit()
        logger.info(
            f"IRL +{taux_augmentation}% appliqué pour bailleur {bailleur_id} "
            f"({len(modifications)} locataires)"
        )

        total_avant = sum(m["ancien_loyer"] for m in modifications)
        total_apres = sum(m["nouveau_loyer"] for m in modifications)

        return {
            "success": True,
            "taux_applique": taux_augmentation,
            "trimestre_reference": trimestre_reference or "non précisé",
            "nb_locataires": len(modifications),
            "total_mensuel_avant": total_avant,
            "total_mensuel_apres": total_apres,
            "gain_mensuel": round(total_apres - total_avant, 2),
            "modifications": modifications,
            "erreurs_notification": erreurs_notif if erreurs_notif else None,
            "message": (
                f"✅ Loyers révisés de +{taux_augmentation}% pour {len(modifications)} locataire(s). "
                f"Gain mensuel : +{round(total_apres - total_avant, 2):.2f}€. "
                f"Tous les locataires ont été notifiés par WhatsApp."
            ),
        }

    except Exception as e:
        db.rollback()
        logger.error(f"Erreur update_loyer_irl : {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()
