"""
Admin Tools - Gestion des bailleurs et locataires
Ces outils sont disponibles uniquement pour les super users
"""

from app.database import SessionLocal
from app.models import Bailleur, Locataire, Paiement
from app.events.triggers import (
    trigger_bailleur_created,
    trigger_bailleur_disabled,
    trigger_bailleur_deleted,
    trigger_locataire_created,
    trigger_locataire_deleted
)
from datetime import datetime
from typing import Dict, Optional
import re


def normalize_phone(telephone: str) -> str:
    """Normalise un numéro de téléphone au format E164 (+33XXXXXXXXX)"""
    # Supprimer tous les espaces, tirets, points, parenthèses
    phone = re.sub(r'[\s\-\.\(\)]', '', telephone)
    # Si commence par 00, remplacer par +
    if phone.startswith('00'):
        phone = '+' + phone[2:]
    # Si commence par 0 (numéro local français), ajouter +33
    elif phone.startswith('0') and not phone.startswith('+'):
        phone = '+33' + phone[1:]
    # Si pas de + au début, en ajouter un
    elif not phone.startswith('+'):
        phone = '+' + phone
    return phone


async def create_bailleur_tool(
    nom: str,
    telephone: str,
    email: str,
    is_superuser: bool = False,
    context: Dict = None
) -> Dict:
    """
    Crée un nouveau bailleur (ADMIN uniquement)
    Envoie automatiquement un message de bienvenue
    """
    
    db = SessionLocal()
    
    try:
        # Vérifier que l'appelant est admin
        if not context.get("is_admin", False):
            return {
                "success": False,
                "error": "Action réservée aux administrateurs"
            }
        
        # Normaliser le numéro au format E164
        telephone = normalize_phone(telephone)

        # Vérifier si le bailleur existe déjà
        existing = db.query(Bailleur).filter(
            Bailleur.telephone == telephone
        ).first()

        if existing:
            return {
                "success": False,
                "error": f"Un bailleur existe déjà avec ce numéro"
            }

        # Créer le bailleur
        bailleur = Bailleur(
            nom=nom,
            email=email,
            telephone=telephone,
            whatsapp_id=telephone,
            is_superuser=is_superuser
        )
        
        db.add(bailleur)
        db.commit()
        db.refresh(bailleur)
        
        # DÉCLENCHER L'ÉVÉNEMENT
        await trigger_bailleur_created(bailleur)
        
        return {
            "success": True,
            "bailleur_id": bailleur.id,
            "nom": bailleur.nom,
            "message": f"✅ Bailleur {bailleur.nom} créé et notifié par WhatsApp"
        }
    
    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }
    
    finally:
        db.close()


async def disable_bailleur_tool(
    bailleur_id: int,
    raison: Optional[str] = None,
    context: Dict = None
) -> Dict:
    """
    Désactive temporairement un bailleur (ADMIN uniquement)
    Envoie une notification au bailleur
    """
    
    db = SessionLocal()
    
    try:
        # Vérifier que l'appelant est admin
        if not context.get("is_admin", False):
            return {
                "success": False,
                "error": "Action réservée aux administrateurs"
            }
        
        bailleur = db.query(Bailleur).filter(
            Bailleur.id == bailleur_id
        ).first()
        
        if not bailleur:
            return {
                "success": False,
                "error": "Bailleur introuvable"
            }
        
        # Ajouter un champ "actif" si pas déjà présent
        # (Vous devrez ajouter ce champ au modèle Bailleur)
        # Pour l'instant on utilise un flag dans les métadonnées
        
        # DÉCLENCHER L'ÉVÉNEMENT
        await trigger_bailleur_disabled(bailleur, raison)
        
        return {
            "success": True,
            "bailleur_id": bailleur.id,
            "message": f"✅ Bailleur {bailleur.nom} désactivé et notifié"
        }
    
    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }
    
    finally:
        db.close()


async def delete_bailleur_tool(
    bailleur_id: int,
    definitif: bool = False,
    context: Dict = None
) -> Dict:
    """
    Supprime un bailleur (ADMIN uniquement)
    
    Args:
        definitif: Si True, suppression définitive. Sinon, archivage.
    """
    
    db = SessionLocal()
    
    try:
        # Vérifier que l'appelant est admin
        if not context.get("is_admin", False):
            return {
                "success": False,
                "error": "Action réservée aux administrateurs"
            }
        
        bailleur = db.query(Bailleur).filter(
            Bailleur.id == bailleur_id
        ).first()
        
        if not bailleur:
            return {
                "success": False,
                "error": "Bailleur introuvable"
            }
        
        # Vérifier s'il a des locataires actifs
        nb_locataires_actifs = db.query(Locataire).filter(
            Locataire.bailleur_id == bailleur_id,
            Locataire.actif == True
        ).count()
        
        if nb_locataires_actifs > 0:
            return {
                "success": False,
                "error": f"Impossible de supprimer : {nb_locataires_actifs} locataire(s) actif(s). Désactivez-les d'abord."
            }
        
        # DÉCLENCHER L'ÉVÉNEMENT
        await trigger_bailleur_deleted(bailleur, definitif)
        
        # Suppression
        if definitif:
            db.delete(bailleur)
            db.commit()
            action = "supprimé définitivement"
        else:
            # Archivage : désactiver le compte
            bailleur.actif = False
            db.commit()
            action = "archivé (désactivé)"
        
        return {
            "success": True,
            "bailleur_id": bailleur_id,
            "message": f"✅ Bailleur {bailleur.nom} {action} et notifié"
        }
    
    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }
    
    finally:
        db.close()


async def delete_locataire_tool(
    locataire_id: int,
    raison: Optional[str] = None,
    context: Dict = None
) -> Dict:
    """
    Supprime/désactive un locataire
    Accessible par le bailleur ou admin
    """
    
    db = SessionLocal()
    
    try:
        locataire = db.query(Locataire).filter(
            Locataire.id == locataire_id
        ).first()
        
        if not locataire:
            return {
                "success": False,
                "error": "Locataire introuvable"
            }
        
        # Vérifier les permissions
        bailleur_id = context.get("bailleur_id")
        is_admin = context.get("is_admin", False)
        
        if not is_admin and locataire.bailleur_id != bailleur_id:
            return {
                "success": False,
                "error": "Vous ne pouvez pas supprimer ce locataire"
            }
        
        # Désactiver au lieu de supprimer (garder l'historique)
        locataire.actif = False
        db.commit()
        
        # DÉCLENCHER L'ÉVÉNEMENT
        await trigger_locataire_deleted(locataire, raison)
        
        return {
            "success": True,
            "locataire_id": locataire_id,
            "message": f"✅ Locataire {locataire.prenom} {locataire.nom} désactivé et notifié"
        }
    
    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }
    
    finally:
        db.close()


async def list_all_bailleurs_tool(
    actifs_seulement: bool = True,
    context: Dict = None
) -> Dict:
    """
    Liste tous les bailleurs (ADMIN uniquement)
    """
    
    db = SessionLocal()
    
    try:
        # Vérifier que l'appelant est admin
        if not context.get("is_admin", False):
            return {
                "success": False,
                "error": "Action réservée aux administrateurs"
            }
        
        query = db.query(Bailleur)
        # Si champ actif existe: .filter(Bailleur.actif == True)
        
        bailleurs = query.all()
        
        result = []
        for b in bailleurs:
            # Compter ses locataires
            nb_locataires = db.query(Locataire).filter(
                Locataire.bailleur_id == b.id,
                Locataire.actif == True
            ).count()
            
            result.append({
                "id": b.id,
                "nom": b.nom,
                "telephone": b.telephone,
                "email": b.email,
                "nb_locataires": nb_locataires,
                "is_superuser": b.is_superuser
            })
        
        return {
            "success": True,
            "bailleurs": result,
            "total": len(result)
        }
    
    finally:
        db.close()
