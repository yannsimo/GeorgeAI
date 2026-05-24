"""
Tool de connexion bancaire Bridge API
Permet au bailleur de connecter son compte bancaire via Open Banking (PSD2)
"""

from app.database import SessionLocal
from app.models import Bailleur, BailleurCompte
from app.services.bridge_service import BridgeService
from app.config import settings
import logging

logger = logging.getLogger(__name__)

bridge_service = BridgeService()


async def connect_bank_account_tool(
    bailleur_id: int,
    context: dict = None
) -> dict:
    """
    Initie la connexion bancaire Bridge API pour un bailleur.
    Génère l'URL que le bailleur doit ouvrir pour connecter sa banque.
    """

    if not bridge_service.is_configured():
        return {
            "success": False,
            "message": (
                "Bridge API non configuré. "
                "Veuillez ajouter BRIDGE_CLIENT_ID et BRIDGE_CLIENT_SECRET dans la configuration."
            )
        }

    redirect_url = f"{settings.APP_BASE_URL}/webhook/bridge/callback"

    db = SessionLocal()
    try:
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()
        if not bailleur:
            return {"success": False, "message": "Bailleur introuvable"}

        # Vérifier si un compte Bridge existe déjà
        compte = db.query(BailleurCompte).filter(
            BailleurCompte.bailleur_id == bailleur_id
        ).first()

        if not compte:
            # Créer un utilisateur Bridge pour ce bailleur
            external_id = f"bailleur_{bailleur_id}"
            bridge_user = await bridge_service.create_user(external_id)

            compte = BailleurCompte(
                bailleur_id=bailleur_id,
                bridge_user_uuid=bridge_user.get("uuid"),
                statut="pending"
            )
            db.add(compte)
            db.commit()
            db.refresh(compte)

        # Authentifier et obtenir un access_token
        auth_data = await bridge_service.authenticate_user(compte.bridge_user_uuid)
        access_token = auth_data.get("access_token")

        if not access_token:
            return {
                "success": False,
                "message": "Impossible d'obtenir un token d'accès Bridge."
            }

        # Générer l'URL de connexion bancaire (Bridge Connect)
        connect_url = await bridge_service.get_connect_url(
            access_token=access_token,
            redirect_url=redirect_url,
            prefill_email=bailleur.email
        )

        if not connect_url:
            return {
                "success": False,
                "message": "Impossible de générer le lien de connexion bancaire."
            }

        return {
            "success": True,
            "connect_url": connect_url,
            "message": (
                f"Lien de connexion bancaire généré pour {bailleur.nom}. "
                "Le bailleur doit ouvrir ce lien pour connecter son compte bancaire."
            )
        }

    except Exception as e:
        logger.error(f"Erreur connexion bancaire bailleur {bailleur_id}: {e}", exc_info=True)
        return {
            "success": False,
            "message": f"Erreur lors de la génération du lien : {str(e)}"
        }
    finally:
        db.close()
