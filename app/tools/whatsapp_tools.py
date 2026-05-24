"""
WhatsApp Tools - Actions WhatsApp pour l'Agent IA
"""

from app.services.whatsapp_service import WhatsAppService
from typing import Dict, Any


async def send_whatsapp_tool(to: str, message: str, context: Dict = None) -> Dict[str, Any]:
    """
    Envoie un message WhatsApp

    Args:
        to: Numéro du destinataire (format +33...)
        message: Contenu du message
        context: Contexte (non utilisé ici)

    Returns:
        Résultat de l'envoi
    """

    whatsapp = WhatsAppService()

    try:
        result = whatsapp.send_message(to, message)
        return {
            "success": True,
            "message_sid": result.get("sid"),
            "to": to,
            "message": "Message envoyé avec succès"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


async def send_template_whatsapp_tool(
        to: str,
        template: str,
        data: Dict[str, Any],
        context: Dict = None
) -> Dict[str, Any]:
    """
    Envoie un message WhatsApp pré-formaté

    Args:
        to: Numéro du destinataire
        template: Type de template (welcome_locataire, payment_received, etc.)
        data: Données pour remplir le template
        context: Contexte (non utilisé ici)

    Returns:
        Résultat de l'envoi
    """

    whatsapp = WhatsAppService()

    try:
        result = whatsapp.send_template_message(to, template, **data)
        return {
            "success": True,
            "message_sid": result.get("sid"),
            "template": template,
            "message": "Template envoyé avec succès"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }