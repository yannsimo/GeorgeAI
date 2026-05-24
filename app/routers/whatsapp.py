"""
Router WhatsApp - Reçoit les messages et délègue à l'Agent IA
"""

from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Bailleur, Locataire, Message, Paiement
from app.services.whatsapp_service import WhatsAppService
from app.core.agent import AIAgent
from datetime import datetime
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/webhook", tags=["whatsapp"])

whatsapp = WhatsAppService()
agent = AIAgent()


@router.post("/whatsapp")
async def whatsapp_webhook(request: Request, db: Session = Depends(get_db)):
    """Webhook pour recevoir les messages WhatsApp"""

    logger.info("=" * 60)
    logger.info("WEBHOOK WHATSAPP APPELE !")
    logger.info("=" * 60)

    try:
        # Parser les données
        form_data = await request.form()
        form_dict = dict(form_data)

        # Log clé : affiche NumMedia et les MediaUrl pour diagnostiquer la réception des fichiers
        num_media = int(form_dict.get("NumMedia", 0))
        logger.info(
            f"WEBHOOK RAW: NumMedia={num_media} "
            f"MediaUrl0={form_dict.get('MediaUrl0')} "
            f"MediaContentType0={form_dict.get('MediaContentType0')} "
            f"Body={repr(form_dict.get('Body', ''))[:80]}"
        )
        logger.debug(f"Donnees completes recues : {form_dict}")

        # Extraire le message
        msg_data = whatsapp.parse_incoming_message(form_dict)

        # Si le body est vide (fichier envoyé sans texte), substituer un message descriptif
        if not msg_data['body'] and msg_data.get('media_url'):
            ct = (msg_data.get('media_content_type') or "").lower()
            if "pdf" in ct:
                msg_data['body'] = "📄 Document PDF reçu"
            elif "word" in ct or "officedocument" in ct or "msword" in ct:
                msg_data['body'] = "📄 Document Word reçu"
            elif "image" in ct:
                msg_data['body'] = "📷 Image reçue"
            else:
                msg_data['body'] = "📎 Fichier reçu"

        logger.info(
            f"Message parse : From={msg_data['from']} Body={msg_data['body']} "
            f"SID={msg_data['message_sid']} "
            f"NumMedia={msg_data.get('num_media', 0)} "
            f"MediaUrl={msg_data.get('media_url')} "
            f"MediaContentType={msg_data.get('media_content_type')}"
        )

        # Enregistrer en DB
        message = Message(
            whatsapp_id=msg_data['from'],
            direction="IN",
            contenu=msg_data['body'],
            message_sid=msg_data['message_sid']
        )
        db.add(message)
        db.commit()

        logger.info("Message enregistre en DB")

        # CHARGER L'HISTORIQUE DE CONVERSATION (10 derniers messages, hors message actuel)
        history_raw = db.query(Message).filter(
            Message.whatsapp_id == msg_data['from']
        ).order_by(Message.created_at.asc()).all()

        # Exclure le message actuel (dernier enregistré)
        history_raw = history_raw[:-1]
        # Garder au maximum les 10 derniers messages
        history_raw = history_raw[-10:]

        # Construire la liste en fusionnant les messages consécutifs du même rôle
        conversation_history = []
        for hmsg in history_raw:
            role = "user" if hmsg.direction == "IN" else "assistant"
            if conversation_history and conversation_history[-1]["role"] == role:
                conversation_history[-1]["content"] += "\n" + hmsg.contenu
            else:
                conversation_history.append({"role": role, "content": hmsg.contenu})

        # S'assurer que l'historique commence par un message "user"
        while conversation_history and conversation_history[0]["role"] == "assistant":
            conversation_history.pop(0)

        logger.info(f"Historique charge : {len(conversation_history)} messages")

        # IDENTIFIER QUI PARLE
        logger.info(f"Recherche bailleur avec numero : {msg_data['from']}")

        bailleur = db.query(Bailleur).filter(
            Bailleur.whatsapp_id == msg_data['from']
        ).first()

        if not bailleur:
            bailleur = db.query(Bailleur).filter(
                Bailleur.telephone == msg_data['from']
            ).first()

            if bailleur:
                logger.info(f"Bailleur trouve par telephone : {bailleur.nom}")
                bailleur.whatsapp_id = msg_data['from']
                db.commit()
        else:
            logger.info(f"Bailleur trouve par whatsapp_id : {bailleur.nom}")

        if not bailleur:
            # ── Essayer d'identifier un locataire ──────────────────────────
            logger.info("Bailleur non trouvé, recherche d'un locataire...")

            locataire = db.query(Locataire).filter(
                Locataire.whatsapp_id == msg_data['from']
            ).first()

            if not locataire:
                locataire = db.query(Locataire).filter(
                    Locataire.telephone == msg_data['from']
                ).first()
                if locataire:
                    locataire.whatsapp_id = msg_data['from']
                    db.commit()

            if locataire and locataire.actif:
                logger.info(f"Locataire identifié : {locataire.prenom} {locataire.nom} (ID: {locataire.id})")

                context_loc = {
                    "user_type": "locataire",
                    "locataire_id": locataire.id,
                    "locataire_nom": f"{locataire.prenom} {locataire.nom}",
                    "bailleur_id": locataire.bailleur_id,
                    "appartement": locataire.appartement or "",
                    "adresse": locataire.adresse or "",
                    "loyer": locataire.loyer_mensuel,
                    "charges": getattr(locataire, "charges", 0) or 0,
                    "jour_echeance": locataire.jour_echeance,
                    "email": locataire.email or "",
                    "media_url": msg_data.get("media_url"),
                    "media_content_type": msg_data.get("media_content_type"),
                }

                available_tools_loc = [
                    "get_my_payment_status",
                    "send_my_receipt",
                    "notify_payment_made",
                ]

                response_text = await agent.process_message(
                    user_message=msg_data['body'],
                    context=context_loc,
                    available_tools=available_tools_loc,
                    conversation_history=conversation_history,
                )

                whatsapp.send_message(msg_data['from'], response_text)

                response_msg = Message(
                    whatsapp_id=msg_data['from'],
                    direction="OUT",
                    contenu=response_text,
                )
                db.add(response_msg)
                db.commit()
                return {"status": "ok"}

            # ── Utilisateur inconnu ─────────────────────────────────────────
            logger.warning("Ni bailleur ni locataire trouvé !")
            response_text = """👋 Bonjour !

Je ne vous reconnais pas encore.

Pour vous enregistrer, contactez l'administrateur."""

            whatsapp.send_message(msg_data['from'], response_text)
            return {"status": "ok"}

        logger.info(f"Bailleur identifie : {bailleur.nom} (ID: {bailleur.id})")
        logger.info(f"Super user : {bailleur.is_superuser}")

        # PRÉPARER LE CONTEXTE
        logger.info("Preparation du contexte...")

        locataires = db.query(Locataire).filter(
            Locataire.bailleur_id == bailleur.id,
            Locataire.actif == True
        ).all()

        logger.info(f"Locataires trouves : {len(locataires)}")

        mois_actuel = datetime.now().month
        annee_actuelle = datetime.now().year

        paiements = db.query(Paiement).join(Locataire).filter(
            Locataire.bailleur_id == bailleur.id,
            Paiement.mois == mois_actuel,
            Paiement.annee == annee_actuelle
        ).all()

        logger.info(f"Paiements trouves : {len(paiements)}")

        # Construire le contexte
        context = {
            "user_type": "superuser" if bailleur.is_superuser else "bailleur",
            "bailleur_id": bailleur.id,
            "bailleur_nom": bailleur.nom,
            "is_admin": bailleur.is_superuser,
            "nb_locataires": len(locataires),
            "locataires": [
                {
                    "id": loc.id,
                    "nom": f"{loc.prenom} {loc.nom}",
                    "appartement": loc.appartement,
                    "loyer": loc.loyer_mensuel
                }
                for loc in locataires
            ],
            "stats": {
                "payes": sum(1 for p in paiements if p.statut.value == "PAYE"),
                "impayes": sum(1 for p in paiements if p.statut.value == "IMPAYE"),
                "total_attendu": sum(p.montant_du for p in paiements)
            },
            "media_url": msg_data.get("media_url"),
            "media_content_type": msg_data.get("media_content_type"),
            "has_signature": bool(bailleur.signature_path),
            "signature_path": bailleur.signature_path,
            "has_contract_template": bool(getattr(bailleur, "contrat_template_text", None)),
            "bailleur_whatsapp": msg_data['from'],
        }

        logger.info("Contexte pret")

        # UTILISER L'AGENT IA
        logger.info("Appel de l'Agent IA...")

        # Outils disponibles selon le rôle
        if bailleur.is_superuser:
            available_tools = None  # Superuser : accès à tous les outils
        else:
            available_tools = [
                "get_locataires", "get_paiements", "get_stats",
                "update_paiement", "create_locataire", "update_locataire",
                "get_locataire_profile",
                "send_whatsapp", "send_template_whatsapp",
                "send_email", "send_receipt_email",
                "generate_bail_contract",
                "send_bail_contract_email",
                "check_template_missing_fields",
                "save_contract_template",
                "delete_contract_template",
                "connect_bank_account",
                "save_signature",
                "generate_excel",
                "update_loyer_irl",
                "create_garant",
                "get_garant",
            ]

        response_text = await agent.process_message(
            user_message=msg_data['body'],
            context=context,
            available_tools=available_tools,
            conversation_history=conversation_history,
        )

        logger.info(f"Reponse generee ({len(response_text)} caracteres) : {response_text[:100]}...")

        # ENVOYER LA RÉPONSE
        logger.info("Envoi de la reponse WhatsApp...")
        whatsapp.send_message(msg_data['from'], response_text)
        logger.info("Reponse envoyee !")

        # Enregistrer la réponse en DB
        response_msg = Message(
            whatsapp_id=msg_data['from'],
            direction="OUT",
            contenu=response_text
        )
        db.add(response_msg)
        db.commit()

        logger.info("WEBHOOK TERMINE AVEC SUCCES")

    except Exception as e:
        logger.error(f"ERREUR DANS LE WEBHOOK : {e}", exc_info=True)

        from_number = msg_data.get('from', '+33784831212') if 'msg_data' in locals() else '+33784831212'
        whatsapp.send_message(from_number, "Désolé, une erreur s'est produite.")

    return {"status": "ok"}

@router.get("/whatsapp")
async def whatsapp_webhook_get(request: Request):
    """Vérification Twilio"""
    return {"status": "ok", "version": "2.0"}
