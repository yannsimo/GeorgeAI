"""
Signature Tools - Sauvegarde de la signature bailleur depuis WhatsApp
"""

import os
import logging
from typing import Dict, Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

SIGNATURES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "signatures")
TMP_DIR = "/tmp"


def restore_signature_to_tmp(bailleur) -> str | None:
    """
    Si la signature n'est plus sur disque (redéploiement Railway),
    la recrée depuis bailleur.signature_data en DB.
    Retourne le chemin du fichier, ou None si pas de signature.
    """
    if not bailleur or not bailleur.signature_data:
        return None
    tmp_path = os.path.join(TMP_DIR, f"bailleur_{bailleur.id}.jpg")
    if not os.path.exists(tmp_path):
        try:
            with open(tmp_path, "wb") as f:
                f.write(bailleur.signature_data)
        except Exception as e:
            logger.error(f"Impossible de restaurer la signature depuis DB : {e}")
            return None
    return tmp_path


async def save_signature_tool(media_url: str, context: Dict = None) -> Dict[str, Any]:
    """
    Télécharge l'image de signature depuis Twilio et la sauvegarde sur disque.
    Met à jour Bailleur.signature_path en base de données.

    Args:
        media_url: URL Twilio de l'image (MediaUrl0)
        context: Contexte agent (doit contenir bailleur_id)

    Returns:
        dict avec success, signature_path ou error
    """
    from app.database import SessionLocal
    from app.models import Bailleur

    if not media_url:
        return {"success": False, "error": "Aucune URL média fournie"}

    bailleur_id = context.get("bailleur_id") if context else None
    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant dans le contexte"}

    # Créer le dossier signatures/ si nécessaire
    os.makedirs(SIGNATURES_DIR, exist_ok=True)

    try:
        # Télécharger l'image depuis Twilio (authentification SID/Token requise)
        async with httpx.AsyncClient() as client:
            response = await client.get(
                media_url,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                timeout=30.0,
                follow_redirects=True,
            )
            response.raise_for_status()

        # Déterminer l'extension depuis le Content-Type de la réponse
        content_type = response.headers.get("content-type", "image/jpeg").split(";")[0].strip()
        ext_map = {
            "image/jpeg": ".jpg",
            "image/jpg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "image/gif": ".gif",
        }
        ext = ext_map.get(content_type, ".jpg")

        # Toujours convertir en JPEG pour compatibilité fpdf
        image_bytes = response.content
        try:
            from PIL import Image
            import io as _io
            img = Image.open(_io.BytesIO(image_bytes)).convert("RGB")
            buf = _io.BytesIO()
            img.save(buf, format="JPEG", quality=90)
            image_bytes = buf.getvalue()
            ext = ".jpg"
        except Exception:
            pass  # PIL non dispo → garder le format original

        # Sauvegarder sur disque (local) ET dans /tmp/ (Railway)
        os.makedirs(SIGNATURES_DIR, exist_ok=True)
        signature_path_local = os.path.join(SIGNATURES_DIR, f"bailleur_{bailleur_id}{ext}")
        signature_path_tmp = os.path.join(TMP_DIR, f"bailleur_{bailleur_id}.jpg")

        for path in [signature_path_local, signature_path_tmp]:
            try:
                with open(path, "wb") as f:
                    f.write(image_bytes)
            except Exception:
                pass  # /tmp/ toujours disponible, local peut échouer sur Railway

        # Utiliser /tmp/ comme chemin de référence (fonctionne partout)
        signature_path = signature_path_tmp if os.path.exists(signature_path_tmp) else signature_path_local
        logger.info(f"Signature bailleur {bailleur_id} sauvegardée : {signature_path}")

    except Exception as e:
        logger.error(f"Erreur téléchargement signature : {e}")
        return {"success": False, "error": f"Impossible de télécharger l'image : {e}"}

    # Mettre à jour la base de données (path + bytes pour persistance Railway)
    db = SessionLocal()
    try:
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()
        if not bailleur:
            return {"success": False, "error": f"Bailleur {bailleur_id} introuvable"}

        bailleur.signature_path = signature_path
        bailleur.signature_data = image_bytes   # stocké en DB pour survivre aux redéploiements
        db.commit()
        logger.info(f"Bailleur {bailleur_id} : signature sauvegardée en DB (bytes + path)")

    except Exception as e:
        db.rollback()
        logger.error(f"Erreur mise à jour DB signature : {e}")
        return {"success": False, "error": f"Erreur base de données : {e}"}
    finally:
        db.close()

    return {
        "success": True,
        "signature_path": signature_path,
        "message": "Signature enregistrée avec succès ! Elle sera utilisée sur vos prochaines quittances.",
    }
