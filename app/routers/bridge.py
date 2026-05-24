"""
Router Bridge API - Webhooks Open Banking (PSD2)
Reçoit les notifications de transactions bancaires de Bridge
"""

from fastapi import APIRouter, Request, HTTPException, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import BailleurCompte
from app.services.bridge_service import BridgeService
from app.tools.payment_matching import match_transaction_to_payment
from datetime import datetime
import json
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook/bridge", tags=["bridge"])

bridge_service = BridgeService()


@router.post("")
async def bridge_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Reçoit les webhooks Bridge API :
    - item.created       : bailleur a connecté sa banque
    - item.refreshed     : transactions mises à jour → matching automatique
    - item.refresh.failed: erreur de synchronisation
    """
    # Lire le body brut pour vérifier la signature HMAC
    payload_bytes = await request.body()
    signature = request.headers.get("X-Bridge-Signature", "")

    if not bridge_service.verify_webhook_signature(payload_bytes, signature):
        logger.warning("Signature Bridge invalide !")
        raise HTTPException(status_code=401, detail="Signature Bridge invalide")

    try:
        data = json.loads(payload_bytes)
    except Exception as e:
        logger.error(f"Payload Bridge invalide : {e}")
        raise HTTPException(status_code=400, detail="Payload JSON invalide")

    event_type = data.get("type", "")
    logger.info(f"Webhook Bridge recu : {event_type}")

    if event_type == "item.created":
        await _handle_item_created(data, db)
    elif event_type in ("item.refreshed", "item.updated"):
        await _handle_item_refreshed(data, db)
    elif event_type == "item.refresh.failed":
        await _handle_item_refresh_failed(data, db)
    else:
        logger.info(f"Evenement Bridge non gere : {event_type}")

    return {"status": "ok"}


@router.get("/callback")
async def bridge_callback(request: Request, db: Session = Depends(get_db)):
    """
    URL de retour après connexion bancaire Bridge Connect.
    Le bailleur est redirigé ici après avoir connecté sa banque.
    """
    params = dict(request.query_params)
    item_id = params.get("item_id")

    logger.info(f"Bridge callback recu : {params}")

    if item_id:
        try:
            item_id_int = int(item_id)
            # Associer cet item_id au compte Bridge le plus récent sans item_id
            compte = db.query(BailleurCompte).filter(
                BailleurCompte.bridge_item_id == None,
                BailleurCompte.statut == "pending"
            ).order_by(BailleurCompte.created_at.desc()).first()

            if compte:
                compte.bridge_item_id = item_id_int
                compte.statut = "active"
                db.commit()
                logger.info(
                    f"Item Bridge {item_id} associe au bailleur {compte.bailleur_id}"
                )
        except (ValueError, Exception) as e:
            logger.error(f"Erreur callback Bridge : {e}")

    return {
        "status": "ok",
        "message": "Compte bancaire connecte avec succes ! Vous pouvez fermer cette page."
    }


# --- Handlers internes ---

async def _handle_item_created(data: dict, db: Session):
    """Item créé = bailleur a connecté sa banque avec succès"""
    item = data.get("item", {})
    item_id = item.get("id")

    compte = db.query(BailleurCompte).filter(
        BailleurCompte.bridge_item_id == item_id
    ).first()

    if compte:
        compte.statut = "active"
        db.commit()
        logger.info(
            f"Bailleur {compte.bailleur_id} : compte bancaire active (item {item_id})"
        )


async def _handle_item_refreshed(data: dict, db: Session):
    """
    Item rafraîchi = nouvelles transactions disponibles.
    Déclenche le matching automatique pour le bailleur concerné.
    """
    item = data.get("item", {})
    item_id = item.get("id")

    compte = db.query(BailleurCompte).filter(
        BailleurCompte.bridge_item_id == item_id
    ).first()

    if not compte:
        logger.warning(f"Aucun compte trouve pour item Bridge {item_id}")
        return

    bailleur_id = compte.bailleur_id
    logger.info(f"Bailleur {bailleur_id} : synchronisation des transactions")

    try:
        # Rafraîchir le token si nécessaire
        new_token = await bridge_service.refresh_token_if_needed(
            compte.bridge_user_uuid,
            compte.token_expires_at
        )
        if new_token:
            compte.access_token = new_token
            db.commit()

        access_token = new_token or compte.access_token
        if not access_token:
            logger.error(f"Bailleur {bailleur_id} : pas de token d'acces")
            return

        # Récupérer les transactions récentes
        transactions = await bridge_service.get_transactions(
            access_token=access_token,
            account_id=compte.bridge_account_id,
            limit=20
        )

        logger.info(
            f"Bailleur {bailleur_id} : {len(transactions)} transactions recuperees"
        )

        # Matching automatique pour chaque transaction
        matched_count = 0
        for tx in transactions:
            try:
                result = await match_transaction_to_payment(tx, bailleur_id)
                if result and result.get("matched"):
                    matched_count += 1
                    logger.info(
                        f"Match reussi : tx {result['transaction_id']} -> "
                        f"{result['locataire_nom']} (score: {result['score_confiance']})"
                    )
            except Exception as e:
                logger.error(f"Erreur matching tx {tx.get('id')}: {e}")

        logger.info(
            f"Bailleur {bailleur_id} : {matched_count}/{len(transactions)} paiements matches"
        )

        # Mise à jour de la date de dernière synchro
        compte.derniere_synchro = datetime.utcnow()
        db.commit()

    except Exception as e:
        logger.error(
            f"Erreur synchronisation bailleur {bailleur_id}: {e}", exc_info=True
        )
        compte.statut = "error"
        db.commit()


async def _handle_item_refresh_failed(data: dict, db: Session):
    """Item refresh échoué = problème de synchronisation bancaire"""
    item = data.get("item", {})
    item_id = item.get("id")

    compte = db.query(BailleurCompte).filter(
        BailleurCompte.bridge_item_id == item_id
    ).first()

    if compte:
        compte.statut = "error"
        db.commit()
        logger.warning(
            f"Bailleur {compte.bailleur_id} : refresh Bridge echoue (item {item_id})"
        )
