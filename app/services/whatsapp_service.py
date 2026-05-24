"""
Service WhatsApp - Gestion des messages via Twilio
"""

from twilio.rest import Client
from app.config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)


class WhatsAppService:
    """Service pour envoyer et recevoir des messages WhatsApp via Twilio"""
    
    def __init__(self):
        self.client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN
        )
        self.from_number = settings.TWILIO_WHATSAPP_NUMBER
    
    def send_message(
        self, 
        to: str, 
        message: str,
        media_url: Optional[str] = None
    ) -> dict:
        """
        Envoie un message WhatsApp
        
        Args:
            to: Numéro du destinataire (format: +33612345678)
            message: Contenu du message
            media_url: URL d'une image/PDF à joindre (optionnel)
        """
        
        # Formater le numéro pour WhatsApp
        to_whatsapp = f"whatsapp:{to}" if not to.startswith("whatsapp:") else to
        
        try:
            # Préparer les paramètres
            params = {
                "from_": self.from_number,
                "to": to_whatsapp,
                "body": message
            }
            
            # Ajouter média si présent
            if media_url:
                params["media_url"] = [media_url]
            
            # Envoyer le message
            message_obj = self.client.messages.create(**params)
            
            logger.info(f"Message envoyé à {to}: {message_obj.sid}")
            
            return {
                "sid": message_obj.sid,
                "status": message_obj.status,
                "to": to,
                "message": message
            }
            
        except Exception as e:
            logger.error(f"Erreur envoi WhatsApp à {to}: {e}")
            raise
    
    def send_template_message(
        self,
        to: str,
        template_type: str,
        **kwargs
    ) -> dict:
        """
        Envoie un message pré-formaté selon un template
        """
        
        templates = {
            "welcome_locataire": self._template_welcome_locataire,
            "payment_received": self._template_payment_received,
            "payment_reminder": self._template_payment_reminder,
            "payment_late": self._template_payment_late,
            "bail_validated": self._template_bail_validated
        }
        
        if template_type not in templates:
            raise ValueError(f"Template inconnu: {template_type}")
        
        message = templates[template_type](**kwargs)
        return self.send_message(to, message)
    
    # === Templates de messages ===
    
    def _template_welcome_locataire(
        self,
        prenom: str,
        appartement: str,
        loyer: float,
        jour_echeance: int,
        iban_bailleur: str = None
    ) -> str:
        """Template de bienvenue pour un nouveau locataire"""
        
        msg = f"""Bonjour {prenom} ! 👋

Vous êtes maintenant connecté(e) à votre espace locataire pour l'appartement *{appartement}*.

📋 *Récapitulatif :*
• Loyer : {loyer}€/mois
• Échéance : Le {jour_echeance} de chaque mois"""

        if iban_bailleur:
            msg += f"\n• IBAN : {iban_bailleur}"
        
        msg += """

Je suis votre assistant disponible 24/7 pour :
✅ Vérifier vos paiements
✅ Obtenir des reçus
✅ Poser vos questions

N'hésitez pas à m'écrire à tout moment !"""
        
        return msg
    
    def _template_payment_received(
        self,
        prenom: str,
        montant: float,
        mois: str,
        date: str
    ) -> str:
        """Template de confirmation de paiement"""
        
        return f"""✅ *Paiement enregistré*

Bonjour {prenom},

Votre loyer de *{mois}* ({montant}€) a bien été reçu le {date}.

Merci ! 😊"""
    
    def _template_payment_reminder(
        self,
        prenom: str,
        montant: float,
        jour_echeance: int,
        jours_restants: int
    ) -> str:
        """Template de rappel avant échéance"""
        
        return f"""📅 *Rappel amical*

Bonjour {prenom},

Petit rappel : votre loyer de {montant}€ est à régler le {jour_echeance} de ce mois ({jours_restants} jours).

Si vous l'avez déjà payé, ce message peut être ignoré ! 😊"""
    
    def _template_payment_late(
        self,
        prenom: str,
        montant: float,
        jours_retard: int
    ) -> str:
        """Template de relance pour retard"""
        
        return f"""⚠️ *Loyer en attente*

Bonjour {prenom},

Nous n'avons pas encore reçu votre loyer de {montant}€ (échéance dépassée de {jours_retard} jour(s)).

Si vous avez effectué le paiement récemment, merci de m'envoyer votre justificatif.

Pour toute difficulté, n'hésitez pas à nous contacter."""
    
    def _template_bail_validated(
        self,
        nom_locataire: str,
        appartement: str,
        loyer: float
    ) -> str:
        """Template de confirmation pour le bailleur"""
        
        return f"""✅ *Locataire enregistré*

Le locataire *{nom_locataire}* a été ajouté avec succès !

📋 Récapitulatif :
• Appartement : {appartement}
• Loyer : {loyer}€/mois

Un message de bienvenue lui a été envoyé sur WhatsApp."""
    
    def parse_incoming_message(self, request_data: dict) -> dict:
        """
        Parse un message WhatsApp entrant depuis Twilio
        """
        
        return {
            "from": request_data.get("From", "").replace("whatsapp:", ""),
            "to": request_data.get("To", "").replace("whatsapp:", ""),
            "body": request_data.get("Body", ""),
            "message_sid": request_data.get("MessageSid"),
            "num_media": int(request_data.get("NumMedia", 0)),
            "media_url": request_data.get("MediaUrl0") if int(request_data.get("NumMedia", 0)) > 0 else None,
            "media_content_type": request_data.get("MediaContentType0") if int(request_data.get("NumMedia", 0)) > 0 else None
        }
