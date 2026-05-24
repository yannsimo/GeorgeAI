"""
Event Handlers - Gère les actions automatiques lors des événements
"""

from app.services.whatsapp_service import WhatsAppService
from app.services.email_service import EmailService
from app.models import Bailleur, Locataire, Paiement
from app.config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# Services
whatsapp_service = WhatsAppService()
# email_service = EmailService()  # À activer quand SendGrid est configuré


class BailleurCreatedHandler:
    """Gère la création d'un bailleur"""
    
    async def handle(self, bailleur: Bailleur):
        """
        Actions lors de la création d'un bailleur:
        1. Message WhatsApp de bienvenue
        2. Email de bienvenue (si configuré)
        3. Notification à l'admin
        """
        
        logger.info(f"🎉 Événement: Bailleur créé - {bailleur.nom}")
        
        # 1. MESSAGE WHATSAPP AU BAILLEUR
        try:
            message = f"""👋 Bonjour {bailleur.nom} !

Bienvenue sur *Loyer Bot* ! 🏠

Votre compte vient d'être créé par l'administrateur.

🤖 Je suis *George*, votre assistant IA personnel pour la gestion locative, disponible 24h/24 sur WhatsApp.

Voici ce que vous pouvez faire dès maintenant :

👥 *Gestion des locataires*
• Ajouter un locataire → _"ajouter un locataire"_
• Voir la liste → _"mes locataires"_
• Supprimer un locataire → _"supprimer locataire"_

💰 *Suivi des paiements*
• Voir les paiements du mois → _"mes paiements"_
• Enregistrer un paiement reçu → _"loyer reçu"_
• Voir les impayés → _"impayés"_

📊 *Statistiques*
• Tableau de bord → _"statistiques"_
• Taux de recouvrement → _"tableau de bord"_

📩 *Communications automatiques*
• Envoyer un rappel → _"envoyer rappel"_
• Envoyer une quittance → _"envoyer quittance"_

💡 *Astuce :* Parlez-moi normalement, je comprends le langage naturel !
Exemple : _"Qui n'a pas payé ce mois ?"_

À votre service ! 😊

— *George* 🤖"""
            
            whatsapp_service.send_message(bailleur.telephone, message)
            logger.info(f"✅ Message de bienvenue envoyé à {bailleur.nom}")
        
        except Exception as e:
            logger.error(f"❌ Erreur envoi WhatsApp à {bailleur.nom}: {e}")
        
        # 2. EMAIL DE BIENVENUE (si email configuré)
        # try:
        #     email_service.send_welcome_bailleur(bailleur.email, bailleur.nom)
        #     logger.info(f"✅ Email de bienvenue envoyé à {bailleur.email}")
        # except Exception as e:
        #     logger.error(f"❌ Erreur envoi email: {e}")
        
        # 3. NOTIFIER L'ADMIN
        try:
            admin_phone = settings.ADMIN_PHONE if hasattr(settings, 'ADMIN_PHONE') else None
            if admin_phone:
                admin_message = f"""✅ *Nouveau bailleur créé*

Nom: {bailleur.nom}
Téléphone: {bailleur.telephone}
Email: {bailleur.email}

Le bailleur a reçu un message de bienvenue."""
                
                whatsapp_service.send_message(admin_phone, admin_message)
        
        except Exception as e:
            logger.error(f"❌ Erreur notification admin: {e}")


class BailleurDisabledHandler:
    """Gère la désactivation d'un bailleur"""
    
    async def handle(self, bailleur: Bailleur, raison: Optional[str] = None):
        """
        Actions lors de la désactivation:
        1. Notifier le bailleur
        2. Notifier l'admin
        """
        
        logger.info(f"⚠️ Événement: Bailleur désactivé - {bailleur.nom}")
        
        # 1. NOTIFIER LE BAILLEUR
        try:
            message = f"""⚠️ *Compte temporairement désactivé*

Bonjour {bailleur.nom},

Votre compte Loyer Bot a été temporairement désactivé."""
            
            if raison:
                message += f"\n\nRaison: {raison}"
            
            message += "\n\nPour toute question, contactez l'administrateur."
            
            whatsapp_service.send_message(bailleur.telephone, message)
            logger.info(f"✅ Notification envoyée à {bailleur.nom}")
        
        except Exception as e:
            logger.error(f"❌ Erreur notification: {e}")


class BailleurDeletedHandler:
    """Gère la suppression d'un bailleur"""
    
    async def handle(self, bailleur: Bailleur, definitif: bool = False):
        """
        Actions lors de la suppression:
        1. Notifier le bailleur
        2. Archiver les données importantes
        3. Notifier l'admin
        """
        
        action = "supprimé définitivement" if definitif else "archivé"
        logger.info(f"🗑️ Événement: Bailleur {action} - {bailleur.nom}")
        
        # 1. NOTIFIER LE BAILLEUR
        try:
            message = f"""❌ *Compte supprimé*

Bonjour {bailleur.nom},

Votre compte Loyer Bot a été {"supprimé définitivement" if definitif else "archivé"}.

Merci d'avoir utilisé nos services.

Pour toute question, contactez l'administrateur."""
            
            whatsapp_service.send_message(bailleur.telephone, message)
        
        except Exception as e:
            logger.error(f"❌ Erreur notification: {e}")
        
        # 2. ARCHIVER LES DONNÉES (si nécessaire)
        # TODO: Sauvegarder dans une table d'archives


class LocataireCreatedHandler:
    """Gère la création d'un locataire"""
    
    async def handle(self, locataire: Locataire):
        """
        Actions lors de la création:
        1. Message WhatsApp au locataire
        2. Email avec infos pratiques
        3. Notification au bailleur
        """
        
        logger.info(f"🎉 Événement: Locataire créé - {locataire.prenom} {locataire.nom}")
        
        # 1. MESSAGE AU LOCATAIRE
        try:
            message = f"""👋 Bonjour {locataire.prenom} !

Vous êtes maintenant enregistré(e) sur *Loyer Bot* pour l'appartement *{locataire.appartement}*.

📋 *Vos informations :*
• Loyer : {locataire.loyer_mensuel}€/mois
• Échéance : Le {locataire.jour_echeance} de chaque mois
• Adresse : {locataire.adresse}

🤖 *Votre assistant IA*

Je suis disponible 24/7 pour :
✅ Vérifier vos paiements
✅ Répondre à vos questions
✅ Vous envoyer des reçus

N'hésitez pas à m'écrire ! 😊"""
            
            whatsapp_service.send_message(locataire.telephone, message)
            logger.info(f"✅ Message envoyé au locataire")
        
        except Exception as e:
            logger.error(f"❌ Erreur envoi au locataire: {e}")
        
        # 2. NOTIFIER LE BAILLEUR
        try:
            bailleur_message = f"""✅ *Nouveau locataire ajouté*

{locataire.prenom} {locataire.nom}
Appartement : {locataire.appartement}
Loyer : {locataire.loyer_mensuel}€/mois

Le locataire a reçu un message de bienvenue."""
            
            whatsapp_service.send_message(
                locataire.bailleur.telephone,
                bailleur_message
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur notification bailleur: {e}")


class LocataireDeletedHandler:
    """Gère la suppression d'un locataire"""
    
    async def handle(self, locataire: Locataire, raison: Optional[str] = None):
        """
        Actions lors de la suppression:
        1. Notifier le locataire
        2. Notifier le bailleur
        """
        
        logger.info(f"🗑️ Événement: Locataire désactivé - {locataire.prenom} {locataire.nom}")
        
        # 1. NOTIFIER LE LOCATAIRE
        try:
            message = f"""⚠️ *Bail résilié*

Bonjour {locataire.prenom},

Votre bail pour l'appartement {locataire.appartement} a été résilié."""
            
            if raison:
                message += f"\n\nRaison: {raison}"
            
            message += "\n\nMerci d'avoir été notre locataire."
            
            whatsapp_service.send_message(locataire.telephone, message)
        
        except Exception as e:
            logger.error(f"❌ Erreur notification locataire: {e}")
        
        # 2. NOTIFIER LE BAILLEUR
        try:
            bailleur_message = f"""✅ *Locataire désactivé*

{locataire.prenom} {locataire.nom} (Appt {locataire.appartement})

Le locataire a été notifié."""
            
            whatsapp_service.send_message(
                locataire.bailleur.telephone,
                bailleur_message
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur notification bailleur: {e}")


class PaymentReceivedHandler:
    """Gère la réception d'un paiement"""
    
    async def handle(self, paiement: Paiement):
        """
        Actions lors d'un paiement:
        1. Notifier le bailleur
        2. Confirmer au locataire
        3. Envoyer quittance
        """
        
        logger.info(f"💰 Événement: Paiement reçu - {paiement.montant_paye}€")
        
        # 1. NOTIFIER LE BAILLEUR
        try:
            mois = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin", 
                    "Juil", "Août", "Sep", "Oct", "Nov", "Déc"][paiement.mois - 1]
            
            message = f"""💰 *Paiement reçu !*

Locataire : {paiement.locataire.prenom} {paiement.locataire.nom}
Appartement : {paiement.locataire.appartement}
Montant : {paiement.montant_paye}€
Période : {mois} {paiement.annee}

✅ Loyer enregistré"""
            
            whatsapp_service.send_message(
                paiement.locataire.bailleur.telephone,
                message
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur notification bailleur: {e}")
        
        # 2. CONFIRMER AU LOCATAIRE
        try:
            confirmation = f"""✅ *Paiement bien reçu*

Merci {paiement.locataire.prenom} !

Votre loyer de {paiement.montant_paye}€ pour {mois} {paiement.annee} a bien été enregistré.

Votre quittance vous sera envoyée par email."""
            
            whatsapp_service.send_message(
                paiement.locataire.telephone,
                confirmation
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur confirmation locataire: {e}")


class PaymentLateHandler:
    """Gère les retards de paiement"""
    
    async def handle(self, paiement: Paiement, jours_retard: int):
        """
        Actions lors d'un retard:
        1. Rappel au locataire
        2. Notification au bailleur
        """
        
        logger.info(f"⚠️ Événement: Paiement en retard - {jours_retard} jours")
        
        # 1. RAPPEL AU LOCATAIRE
        try:
            message = f"""⚠️ *Loyer en attente*

Bonjour {paiement.locataire.prenom},

Votre loyer de {paiement.montant_du}€ n'a pas encore été reçu.

Échéance dépassée de {jours_retard} jour(s).

Merci de régulariser au plus vite."""
            
            whatsapp_service.send_message(
                paiement.locataire.telephone,
                message
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur rappel locataire: {e}")
        
        # 2. NOTIFIER LE BAILLEUR
        try:
            notification = f"""⚠️ *Retard de paiement*

Locataire : {paiement.locataire.prenom} {paiement.locataire.nom}
Appartement : {paiement.locataire.appartement}
Retard : {jours_retard} jour(s)
Montant dû : {paiement.montant_du}€

Un rappel a été envoyé au locataire."""
            
            whatsapp_service.send_message(
                paiement.locataire.bailleur.telephone,
                notification
            )
        
        except Exception as e:
            logger.error(f"❌ Erreur notification bailleur: {e}")
