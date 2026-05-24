"""
Tools pour interagir avec la base de données
Ces fonctions sont appelées par l'Agent IA
"""

from app.database import SessionLocal
from app.models import Bailleur, Locataire, Paiement, StatutPaiement, Appartement, AppartementSolo
from datetime import datetime
from typing import Dict, Any, List, Optional
import re


def _get_bailleur_signature(bailleur) -> str | None:
    """Retourne le chemin de la signature bailleur, en restaurant depuis DB si nécessaire."""
    if not bailleur:
        return None
    import os
    from app.tools.signature_tools import restore_signature_to_tmp
    if bailleur.signature_path and os.path.exists(bailleur.signature_path):
        return bailleur.signature_path
    return restore_signature_to_tmp(bailleur)


def normalize_phone(telephone: str) -> str:
    """Normalise un numéro de téléphone au format E164"""
    phone = re.sub(r'[\s\-\.\(\)]', '', telephone)
    if phone.startswith('00'):
        phone = '+' + phone[2:]
    elif phone.startswith('0') and not phone.startswith('+'):
        phone = '+33' + phone[1:]
    elif not phone.startswith('+'):
        phone = '+' + phone
    return phone


async def get_locataires_tool(
    bailleur_id: int,
    actifs_seulement: bool = True,
    context: Dict = None
) -> List[Dict]:
    """Récupère les locataires d'un bailleur"""
    
    db = SessionLocal()
    
    try:
        query = db.query(Locataire).filter(
            Locataire.bailleur_id == bailleur_id
        )
        
        if actifs_seulement:
            query = query.filter(Locataire.actif == True)
        
        locataires = query.all()
        
        result = []
        for loc in locataires:
            appart = loc.appartement_solo
            result.append({
                "id": loc.id,
                "nom": f"{loc.prenom} {loc.nom}",
                "telephone": loc.telephone,
                "email": loc.email,
                "appartement": loc.appartement,
                "adresse": appart.adresse if appart else loc.adresse,
                "loyer_mensuel": appart.loyer_mensuel if appart else loc.loyer_mensuel,
                "charges": appart.charges if appart else (loc.charges or 0),
                "depot_garantie": appart.depot_garantie if appart else loc.depot_garantie,
                "jour_echeance": appart.jour_echeance if appart else loc.jour_echeance,
                "surface": appart.surface if appart else loc.surface,
                "type_bien": appart.type_bien if appart else None,
                "type_bail": appart.type_bail if appart else None,
                "modalites_paiement": appart.modalites_paiement if appart else None,
                "duree_bail_mois": appart.duree_bail_mois if appart else loc.duree_bail_mois,
                "profession": loc.profession,
                "employeur": loc.employeur,
                "has_garant": loc.garant is not None,
            })
        
        return result
    
    finally:
        db.close()


async def get_paiements_tool(
    bailleur_id: int,
    locataire_id: Optional[int] = None,
    mois: Optional[int] = None,
    annee: Optional[int] = None,
    statut: Optional[str] = None,
    context: Dict = None
) -> List[Dict]:
    """Récupère les paiements"""
    
    db = SessionLocal()
    
    try:
        # Requête de base
        query = db.query(Paiement).join(Locataire).filter(
            Locataire.bailleur_id == bailleur_id
        )
        
        # Filtres optionnels
        if locataire_id:
            query = query.filter(Paiement.locataire_id == locataire_id)
        
        if mois:
            query = query.filter(Paiement.mois == mois)
        
        if annee:
            query = query.filter(Paiement.annee == annee)
        
        if statut:
            query = query.filter(Paiement.statut == StatutPaiement[statut])
        
        paiements = query.all()
        
        result = []
        for p in paiements:
            result.append({
                "id": p.id,
                "locataire_nom": f"{p.locataire.prenom} {p.locataire.nom}",
                "locataire_appartement": p.locataire.appartement,
                "mois": p.mois,
                "annee": p.annee,
                "montant_du": p.montant_du,
                "montant_paye": p.montant_paye,
                "statut": p.statut.value,
                "date_paiement": p.date_paiement.isoformat() if p.date_paiement else None
            })
        
        return result
    
    finally:
        db.close()


async def create_locataire_tool(
    bailleur_id: int,
    nom: str,
    telephone: str,
    adresse: str,
    loyer_mensuel: float,
    jour_echeance: int,
    prenom: str = "",
    appartement: str = "",
    email: str = "",
    # Données du bien (AppartementSolo)
    surface: Optional[float] = None,
    type_bien: Optional[str] = None,
    type_bail: Optional[str] = None,
    modalites_paiement: Optional[str] = None,
    charges: float = 0.0,
    depot_garantie: Optional[float] = None,
    duree_bail_mois: int = 36,
    # Données personnelles du locataire
    date_naissance: Optional[str] = None,
    nationalite: Optional[str] = None,
    profession: Optional[str] = None,
    employeur: Optional[str] = None,
    revenus_mensuels: Optional[float] = None,
    context: Dict = None
) -> Dict:
    """Crée un nouveau locataire et son AppartementSolo associé"""

    db = SessionLocal()

    try:
        telephone = normalize_phone(telephone)

        # Parser date_naissance si fournie
        date_naissance_dt = None
        if date_naissance:
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    date_naissance_dt = datetime.strptime(date_naissance, fmt)
                    break
                except ValueError:
                    continue

        # 1. Créer le locataire (backward compat : tous les champs anciens conservés)
        locataire = Locataire(
            bailleur_id=bailleur_id,
            nom=nom.upper(),
            prenom=prenom.capitalize(),
            telephone=telephone,
            email=email or None,
            appartement=appartement,
            adresse=adresse,
            loyer_mensuel=loyer_mensuel,
            charges=charges,
            depot_garantie=depot_garantie,
            jour_echeance=jour_echeance,
            duree_bail_mois=duree_bail_mois,
            surface=surface,
            date_debut_bail=datetime.now(),
            actif=True,
            # Champs personnels
            date_naissance=date_naissance_dt,
            nationalite=nationalite,
            profession=profession,
            employeur=employeur,
            revenus_mensuels=revenus_mensuels,
        )

        db.add(locataire)
        db.commit()
        db.refresh(locataire)

        # 2. Créer l'Appartement (table mère) + AppartementSolo (table fille)
        appart_solo = AppartementSolo(
            bailleur_id=bailleur_id,
            adresse=adresse,
            surface=surface,
            type_bien=type_bien,
            type_bail=type_bail,
            modalites_paiement=modalites_paiement,
            type="solo",
            locataire_id=locataire.id,
            loyer_mensuel=loyer_mensuel,
            charges=charges,
            depot_garantie=depot_garantie,
            jour_echeance=jour_echeance,
            duree_bail_mois=duree_bail_mois,
        )

        db.add(appart_solo)
        db.commit()

        # 3. Récupérer le bailleur pour signature et email
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()

        # 4. Créer le paiement du mois en cours
        paiement = Paiement(
            locataire_id=locataire.id,
            mois=datetime.now().month,
            annee=datetime.now().year,
            montant_du=loyer_mensuel,
            montant_paye=0.0,
            statut=StatutPaiement.IMPAYE
        )

        db.add(paiement)
        db.commit()

        # 5. Envoyer le contrat de bail par email
        lease_sent = False
        lease_error = None
        try:
            from app.services.email_service import EmailService
            locataire_data = {
                "nom": locataire.nom,
                "prenom": locataire.prenom,
                "email": locataire.email,
                "telephone": locataire.telephone,
                "adresse": locataire.adresse,
                "appartement": locataire.appartement,
                "surface": surface,
                "type_bien": type_bien,
                "type_bail": type_bail,
                "modalites_paiement": modalites_paiement,
                "loyer_mensuel": locataire.loyer_mensuel,
                "charges": charges,
                "depot_garantie": depot_garantie,
                "jour_echeance": locataire.jour_echeance,
                "duree_bail_mois": duree_bail_mois,
                "date_debut_bail": locataire.date_debut_bail.strftime("%d/%m/%Y"),
                "profession": profession,
                "employeur": employeur,
                "bailleur_nom": bailleur.nom if bailleur else "",
                "signature_path": bailleur.signature_path if bailleur else None,
            }
            cc_email = bailleur.email if bailleur else None
            email_service = EmailService()
            result = email_service.send_lease(locataire_data, cc_email=cc_email)
            lease_sent = result.get("success", False)
            if not lease_sent:
                lease_error = result.get("message", "Email non configuré")
        except Exception as e:
            lease_error = str(e)

        # 6. Envoyer le message de bienvenue au locataire via WhatsApp
        welcome_sent = False
        try:
            from app.services.whatsapp_service import WhatsAppService
            bailleur_nom = bailleur.nom if bailleur else "votre bailleur"
            adresse_logement = adresse or locataire.adresse or ""
            loyer_total = round(float(loyer_mensuel) + float(charges), 2)

            welcome_msg = (
                f"Bonjour {locataire.prenom} {locataire.nom} !\n\n"
                f"Je suis *George*, l'assistant de {bailleur_nom}. "
                f"Je gère votre location au :\n"
                f"*{adresse_logement}*\n\n"
                f"Loyer : *{loyer_total} EUR/mois* "
                f"(dont {charges} EUR de charges)\n"
                f"Échéance : le *{jour_echeance}* de chaque mois\n\n"
                f"Via ce numéro WhatsApp, vous pouvez :\n"
                f"- Consulter votre statut de paiement\n"
                f"- Recevoir votre quittance de loyer\n"
                f"- Déclarer un paiement effectué\n\n"
                f"N'hésitez pas à m'écrire si vous avez une question !\n"
                f"— George"
            )
            ws = WhatsAppService()
            ws.send_message(locataire.telephone, welcome_msg)
            welcome_sent = True
        except Exception:
            welcome_sent = False

        return {
            "success": True,
            "locataire_id": locataire.id,
            "appartement_solo_id": appart_solo.id,
            "nom": f"{locataire.prenom} {locataire.nom}",
            "message": f"Locataire {locataire.prenom} {locataire.nom} créé avec succès",
            "contrat_bail_envoye": lease_sent,
            "contrat_bail_detail": lease_error if not lease_sent else "Contrat envoyé par email",
            "welcome_whatsapp_envoye": welcome_sent,
        }

    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }

    finally:
        db.close()


async def update_locataire_tool(
    locataire_id: int,
    # Infos personnelles
    nom: Optional[str] = None,
    prenom: Optional[str] = None,
    telephone: Optional[str] = None,
    email: Optional[str] = None,
    iban: Optional[str] = None,
    date_naissance: Optional[str] = None,
    nationalite: Optional[str] = None,
    profession: Optional[str] = None,
    employeur: Optional[str] = None,
    revenus_mensuels: Optional[float] = None,
    # Infos logement
    adresse: Optional[str] = None,
    appartement: Optional[str] = None,
    surface: Optional[float] = None,
    # Infos financières (sync Locataire + AppartementSolo)
    loyer_mensuel: Optional[float] = None,
    charges: Optional[float] = None,
    depot_garantie: Optional[float] = None,
    jour_echeance: Optional[int] = None,
    duree_bail_mois: Optional[int] = None,
    date_fin_bail: Optional[str] = None,
    # Infos contrat
    type_bien: Optional[str] = None,
    type_bail: Optional[str] = None,
    modalites_paiement: Optional[str] = None,
    context: Dict = None
) -> Dict:
    """Met à jour les informations d'un locataire (et son AppartementSolo si existant)"""

    bailleur_id = context.get("bailleur_id") if context else None

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        if locataire.bailleur_id != bailleur_id:
            return {"success": False, "error": "Ce locataire n'appartient pas à votre compte"}

        # ── Infos personnelles ──────────────────────────────────────────────
        if nom:
            locataire.nom = nom.upper()
        if prenom:
            locataire.prenom = prenom.capitalize()
        if telephone:
            locataire.telephone = normalize_phone(telephone)
        if email is not None:
            locataire.email = email or None
        if iban is not None:
            locataire.iban = iban or None
        if nationalite is not None:
            locataire.nationalite = nationalite
        if profession is not None:
            locataire.profession = profession
        if employeur is not None:
            locataire.employeur = employeur
        if revenus_mensuels is not None:
            locataire.revenus_mensuels = revenus_mensuels
        if date_naissance:
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    locataire.date_naissance = datetime.strptime(date_naissance, fmt)
                    break
                except ValueError:
                    continue

        # ── Infos logement ──────────────────────────────────────────────────
        if adresse:
            locataire.adresse = adresse
        if appartement is not None:
            locataire.appartement = appartement
        if surface is not None:
            locataire.surface = surface

        # ── Infos financières (sync sur Locataire ET AppartementSolo) ──────
        if loyer_mensuel is not None:
            locataire.loyer_mensuel = loyer_mensuel
        if charges is not None:
            locataire.charges = charges
        if depot_garantie is not None:
            locataire.depot_garantie = depot_garantie
        if jour_echeance is not None:
            locataire.jour_echeance = jour_echeance
        if duree_bail_mois is not None:
            locataire.duree_bail_mois = duree_bail_mois
        if date_fin_bail:
            for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                try:
                    locataire.date_fin_bail = datetime.strptime(date_fin_bail, fmt)
                    break
                except ValueError:
                    continue

        # ── Sync AppartementSolo si existant ────────────────────────────────
        appart = locataire.appartement_solo
        if appart:
            if adresse:
                appart.adresse = adresse
            if surface is not None:
                appart.surface = surface
            if type_bien is not None:
                appart.type_bien = type_bien
            if type_bail is not None:
                appart.type_bail = type_bail
            if modalites_paiement is not None:
                appart.modalites_paiement = modalites_paiement
            if loyer_mensuel is not None:
                appart.loyer_mensuel = loyer_mensuel
            if charges is not None:
                appart.charges = charges
            if depot_garantie is not None:
                appart.depot_garantie = depot_garantie
            if jour_echeance is not None:
                appart.jour_echeance = jour_echeance
            if duree_bail_mois is not None:
                appart.duree_bail_mois = duree_bail_mois

        db.commit()

        champs_modifies = [
            k for k, v in {
                "nom": nom, "prenom": prenom, "telephone": telephone,
                "email": email, "adresse": adresse, "loyer_mensuel": loyer_mensuel,
                "charges": charges, "depot_garantie": depot_garantie,
                "jour_echeance": jour_echeance, "surface": surface,
                "type_bien": type_bien, "type_bail": type_bail,
                "profession": profession, "employeur": employeur,
                "nationalite": nationalite, "revenus_mensuels": revenus_mensuels,
                "date_fin_bail": date_fin_bail, "modalites_paiement": modalites_paiement,
            }.items() if v is not None
        ]

        return {
            "success": True,
            "locataire_id": locataire.id,
            "nom": f"{locataire.prenom} {locataire.nom}",
            "champs_modifies": champs_modifies,
            "appart_solo_sync": appart is not None,
            "message": f"Locataire {locataire.prenom} {locataire.nom} mis à jour ({len(champs_modifies)} champ(s))",
        }

    except Exception as e:
        db.rollback()
        return {"success": False, "error": str(e)}

    finally:
        db.close()


async def update_paiement_tool(
    paiement_id: int,
    montant_paye: Optional[float] = None,
    statut: Optional[str] = None,
    date_paiement: Optional[str] = None,
    context: Dict = None
) -> Dict:
    """Met à jour un paiement"""

    import logging
    logger = logging.getLogger(__name__)

    db = SessionLocal()

    try:
        paiement = db.query(Paiement).filter(
            Paiement.id == paiement_id
        ).first()

        if not paiement:
            return {
                "success": False,
                "error": "Paiement introuvable"
            }

        statut_avant = paiement.statut

        # Mettre à jour les champs
        if montant_paye is not None:
            paiement.montant_paye = montant_paye

        if statut:
            paiement.statut = StatutPaiement[statut]

        if date_paiement:
            paiement.date_paiement = datetime.fromisoformat(date_paiement)

        # Déterminer le statut automatiquement si montant changé
        if montant_paye is not None:
            if paiement.montant_paye >= paiement.montant_du:
                paiement.statut = StatutPaiement.PAYE
            elif paiement.montant_paye > 0:
                paiement.statut = StatutPaiement.PARTIEL
            else:
                paiement.statut = StatutPaiement.IMPAYE

        db.commit()
        db.refresh(paiement)

        nouveau_statut = paiement.statut
        vient_detre_paye = (
            statut_avant != StatutPaiement.PAYE
            and nouveau_statut == StatutPaiement.PAYE
        )

        result = {
            "success": True,
            "paiement_id": paiement.id,
            "nouveau_statut": nouveau_statut.value,
            "message": "Paiement mis à jour avec succès",
            "quittance_envoyee": False,
            "notification_locataire": False,
        }

        # ── Actions automatiques si paiement vient d'être marqué PAYÉ ────────
        if vient_detre_paye:
            locataire = paiement.locataire
            bailleur = locataire.bailleur if locataire else None

            noms_mois = [
                "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
            ]
            mois_label = noms_mois[paiement.mois - 1]

            # 1. Notification WhatsApp au locataire
            if locataire and locataire.telephone:
                try:
                    from app.services.whatsapp_service import WhatsAppService
                    whatsapp = WhatsAppService()
                    msg = (
                        f"✅ Bonjour {locataire.prenom} !\n\n"
                        f"Votre paiement de *{paiement.montant_paye:.0f}€* "
                        f"pour *{mois_label} {paiement.annee}* a bien été enregistré.\n\n"
                        f"Merci pour votre règlement dans les délais !\n\n"
                        f"— *George* 🤖"
                    )
                    whatsapp.send_message(locataire.telephone, msg)
                    result["notification_locataire"] = True
                    logger.info(f"Notification paiement → locataire {locataire.id} ({locataire.telephone})")
                except Exception as e:
                    logger.error(f"Erreur notification WhatsApp locataire {locataire.id} : {e}")

            # 2. Envoi automatique de la quittance par email
            if locataire and locataire.email:
                try:
                    from app.services.email_service import EmailService
                    email_service = EmailService()

                    charges = getattr(locataire, "charges", 0) or 0
                    paiement_data = {
                        "locataire": f"{locataire.prenom} {locataire.nom}",
                        "adresse": locataire.adresse or locataire.appartement or "",
                        "loyer": locataire.loyer_mensuel - charges,
                        "charges": charges,
                        "montant": paiement.montant_paye,
                        "mois": mois_label,
                        "annee": paiement.annee,
                        "signature_path": _get_bailleur_signature(bailleur),
                    }

                    cc_email = bailleur.email if bailleur else None
                    email_result = email_service.send_receipt_email(
                        locataire.email,
                        paiement_data,
                        cc_email=cc_email,
                    )

                    if email_result.get("success"):
                        result["quittance_envoyee"] = True
                        result["message"] = (
                            f"Paiement enregistré ✅ — "
                            f"Quittance envoyée à {locataire.email}"
                            + (f" (copie : {cc_email})" if cc_email else "")
                        )
                        logger.info(f"Quittance auto → {locataire.email}")
                    else:
                        logger.warning(f"Quittance non envoyée : {email_result.get('message')}")
                except Exception as e:
                    logger.error(f"Erreur envoi quittance auto locataire {locataire.id} : {e}")

        return result

    except Exception as e:
        db.rollback()
        return {
            "success": False,
            "error": str(e)
        }

    finally:
        db.close()


async def get_stats_tool(
    bailleur_id: int,
    mois: Optional[int] = None,
    annee: Optional[int] = None,
    context: Dict = None
) -> Dict:
    """Récupère les statistiques de paiements"""
    
    db = SessionLocal()
    
    try:
        # Par défaut, mois et année actuels
        if not mois:
            mois = datetime.now().month
        if not annee:
            annee = datetime.now().year
        
        # Récupérer tous les paiements
        paiements = db.query(Paiement).join(Locataire).filter(
            Locataire.bailleur_id == bailleur_id,
            Paiement.mois == mois,
            Paiement.annee == annee
        ).all()
        
        # Calculer les stats
        nb_payes = sum(1 for p in paiements if p.statut == StatutPaiement.PAYE)
        nb_impayes = sum(1 for p in paiements if p.statut == StatutPaiement.IMPAYE)
        nb_partiels = sum(1 for p in paiements if p.statut == StatutPaiement.PARTIEL)
        
        total_attendu = sum(p.montant_du for p in paiements)
        total_recu = sum(p.montant_paye for p in paiements)
        total_restant = total_attendu - total_recu
        
        taux_recouvrement = (total_recu / total_attendu * 100) if total_attendu > 0 else 0
        
        return {
            "mois": mois,
            "annee": annee,
            "nb_paiements": len(paiements),
            "nb_payes": nb_payes,
            "nb_impayes": nb_impayes,
            "nb_partiels": nb_partiels,
            "total_attendu": total_attendu,
            "total_recu": total_recu,
            "total_restant": total_restant,
            "taux_recouvrement": round(taux_recouvrement, 2)
        }

    finally:
        db.close()


async def get_locataire_profile_tool(
    locataire_id: int,
    context: Dict = None
) -> Dict:
    """
    Retourne le profil complet d'un locataire en un seul appel :
    - Infos personnelles (nom, téléphone, email, date_naissance, profession, revenus...)
    - Logement (adresse, surface, type_bien, type_bail, loyer, charges, depot, echeance...)
    - Garant (type, nom ou VISALE, coordonnées)
    - Paiements (historique 6 derniers mois)
    - Bilan (taux de recouvrement, total payé, total dû)
    """
    bailleur_id = context.get("bailleur_id") if context else None

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        if locataire.bailleur_id != bailleur_id:
            return {"success": False, "error": "Ce locataire n'appartient pas à votre compte"}

        appart = locataire.appartement_solo
        garant = locataire.garant

        # ── Infos personnelles ──────────────────────────────────────────────
        infos_perso = {
            "id": locataire.id,
            "nom": locataire.nom,
            "prenom": locataire.prenom,
            "telephone": locataire.telephone,
            "email": locataire.email,
            "iban": locataire.iban,
            "date_naissance": locataire.date_naissance.strftime("%d/%m/%Y") if locataire.date_naissance else None,
            "nationalite": locataire.nationalite,
            "profession": locataire.profession,
            "employeur": locataire.employeur,
            "revenus_mensuels": locataire.revenus_mensuels,
            "actif": locataire.actif,
            "date_debut_bail": locataire.date_debut_bail.strftime("%d/%m/%Y") if locataire.date_debut_bail else None,
        }

        # ── Logement (priorité AppartementSolo, fallback Locataire) ─────────
        logement = {
            "adresse": appart.adresse if appart else locataire.adresse,
            "appartement": locataire.appartement,
            "surface": appart.surface if appart else locataire.surface,
            "type_bien": appart.type_bien if appart else None,
            "type_bail": appart.type_bail if appart else None,
            "modalites_paiement": appart.modalites_paiement if appart else None,
            "loyer_mensuel": appart.loyer_mensuel if appart else locataire.loyer_mensuel,
            "charges": appart.charges if appart else (locataire.charges or 0),
            "total_mensuel": round(
                float(appart.loyer_mensuel if appart else locataire.loyer_mensuel or 0)
                + float(appart.charges if appart else locataire.charges or 0), 2
            ),
            "depot_garantie": appart.depot_garantie if appart else locataire.depot_garantie,
            "jour_echeance": appart.jour_echeance if appart else locataire.jour_echeance,
            "duree_bail_mois": appart.duree_bail_mois if appart else locataire.duree_bail_mois,
            "date_fin_bail": (
                appart.date_fin_bail.strftime("%d/%m/%Y") if appart and appart.date_fin_bail
                else locataire.date_fin_bail.strftime("%d/%m/%Y") if locataire.date_fin_bail
                else None
            ),
            "appartement_solo_id": appart.id if appart else None,
        }

        # ── Garant ──────────────────────────────────────────────────────────
        if garant:
            if garant.type.value == "visale":
                garant_info = {
                    "type": "VISALE",
                    "visale_numero": garant.visale_numero,
                    "visale_date_validite": garant.visale_date_validite.strftime("%d/%m/%Y") if garant.visale_date_validite else None,
                }
            else:
                garant_info = {
                    "type": "Personne physique",
                    "nom": f"{garant.prenom or ''} {garant.nom or ''}".strip(),
                    "telephone": garant.telephone,
                    "email": garant.email,
                    "adresse": garant.adresse,
                    "lien": garant.lien_avec_locataire,
                    "revenus_mensuels": garant.revenus_mensuels,
                    "date_naissance": garant.date_naissance.strftime("%d/%m/%Y") if garant.date_naissance else None,
                }
        else:
            garant_info = None

        # ── Paiements (6 derniers mois) ─────────────────────────────────────
        NOMS_MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                     "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]

        paiements_recents = (
            db.query(Paiement)
            .filter(Paiement.locataire_id == locataire_id)
            .order_by(Paiement.annee.desc(), Paiement.mois.desc())
            .limit(6)
            .all()
        )

        statut_labels = {
            "PAYE": "Payé", "IMPAYE": "Impayé",
            "PARTIEL": "Partiel", "EN_ATTENTE": "En attente",
        }

        historique = [
            {
                "mois": NOMS_MOIS[p.mois - 1],
                "annee": p.annee,
                "statut": statut_labels.get(p.statut.value, p.statut.value),
                "montant_du": p.montant_du,
                "montant_paye": p.montant_paye,
                "date_paiement": p.date_paiement.strftime("%d/%m/%Y") if p.date_paiement else None,
            }
            for p in paiements_recents
        ]

        # ── Bilan global ────────────────────────────────────────────────────
        tous_paiements = db.query(Paiement).filter(Paiement.locataire_id == locataire_id).all()
        total_du = sum(p.montant_du for p in tous_paiements)
        total_paye = sum(p.montant_paye for p in tous_paiements)
        nb_impayes = sum(1 for p in tous_paiements if p.statut.value == "IMPAYE")
        taux = round(total_paye / total_du * 100, 1) if total_du > 0 else 0

        bilan = {
            "total_du": total_du,
            "total_paye": total_paye,
            "total_restant": round(total_du - total_paye, 2),
            "nb_mois_impayes": nb_impayes,
            "taux_recouvrement": taux,
        }

        return {
            "success": True,
            "infos_personnelles": infos_perso,
            "logement": logement,
            "garant": garant_info,
            "historique_paiements": historique,
            "bilan": bilan,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()
