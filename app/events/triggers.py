"""
Triggers - Déclenche les événements automatiquement
"""

from app.events.handlers import (
    BailleurCreatedHandler,
    BailleurDisabledHandler,
    BailleurDeletedHandler,
    LocataireCreatedHandler,
    LocataireDeletedHandler,
    PaymentReceivedHandler,
    PaymentLateHandler
)
from app.models import Bailleur, Locataire, Paiement
from typing import Optional


# Instances des handlers
bailleur_created_handler = BailleurCreatedHandler()
bailleur_disabled_handler = BailleurDisabledHandler()
bailleur_deleted_handler = BailleurDeletedHandler()
locataire_created_handler = LocataireCreatedHandler()
locataire_deleted_handler = LocataireDeletedHandler()
payment_received_handler = PaymentReceivedHandler()
payment_late_handler = PaymentLateHandler()


async def trigger_bailleur_created(bailleur: Bailleur):
    """
    Déclenché quand un bailleur est créé
    
    Actions automatiques:
    - Envoie message WhatsApp de bienvenue
    - Envoie email de bienvenue
    - Notifie l'admin
    """
    await bailleur_created_handler.handle(bailleur)


async def trigger_bailleur_disabled(bailleur: Bailleur, raison: Optional[str] = None):
    """
    Déclenché quand un bailleur est désactivé
    
    Actions automatiques:
    - Envoie notification au bailleur
    - Notifie l'admin
    - Log l'action
    """
    await bailleur_disabled_handler.handle(bailleur, raison)


async def trigger_bailleur_deleted(bailleur: Bailleur, definitif: bool = False):
    """
    Déclenché quand un bailleur est supprimé
    
    Actions automatiques:
    - Envoie notification finale
    - Archive les données
    - Notifie l'admin
    """
    await bailleur_deleted_handler.handle(bailleur, definitif)


async def trigger_locataire_created(locataire: Locataire):
    """
    Déclenché quand un locataire est créé
    
    Actions automatiques:
    - Envoie message WhatsApp au locataire
    - Envoie email avec infos pratiques
    - Notifie le bailleur
    """
    await locataire_created_handler.handle(locataire)


async def trigger_locataire_deleted(locataire: Locataire, raison: Optional[str] = None):
    """
    Déclenché quand un locataire est supprimé/désactivé
    
    Actions automatiques:
    - Envoie notification au locataire
    - Notifie le bailleur
    - Archive les données
    """
    await locataire_deleted_handler.handle(locataire, raison)


async def trigger_payment_received(paiement: Paiement):
    """
    Déclenché quand un paiement est reçu
    
    Actions automatiques:
    - Notifie le bailleur sur WhatsApp
    - Envoie confirmation au locataire
    - Envoie quittance par email
    - Met à jour les stats
    """
    await payment_received_handler.handle(paiement)


async def trigger_payment_late(paiement: Paiement, jours_retard: int):
    """
    Déclenché quand un paiement est en retard
    
    Actions automatiques:
    - Envoie rappel au locataire
    - Notifie le bailleur
    """
    await payment_late_handler.handle(paiement, jours_retard)
