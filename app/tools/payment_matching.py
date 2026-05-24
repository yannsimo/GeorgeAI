"""
Algorithme de matching automatique : transaction Bridge → paiement locataire
Scoring pondéré par critères : montant, nom, date, IBAN
"""

from app.database import SessionLocal
from app.models import Locataire, Paiement, StatutPaiement
from app.events.triggers import trigger_payment_received
from datetime import datetime, date
from typing import Dict, Any, List, Optional, Tuple
import logging
import unicodedata
import re

logger = logging.getLogger(__name__)

SEUIL_CONFIANCE = 60     # Score minimum pour valider le match
SEUIL_AUTO = 85          # Score pour validation automatique sans confirmation


def normalize_name(name: str) -> str:
    """Normalise un nom : minuscules, sans accents, sans caractères spéciaux"""
    if not name:
        return ""
    nfkd = unicodedata.normalize("NFKD", name.lower())
    ascii_name = nfkd.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z\s]", "", ascii_name).strip()


def calculate_matching_score(
    transaction: Dict[str, Any],
    locataire: Locataire,
    paiement: Paiement
) -> Tuple[int, Dict[str, Any]]:
    """
    Calcule un score de matching (0-100) entre une transaction et un locataire.

    Critères et poids :
    - Montant exact (±2% tolérance) : 40 pts
    - Nom dans le libellé           : 35 pts
    - Date proche de l'échéance     : 15 pts
    - IBAN émetteur connu           : 10 pts
    """
    score = 0
    details = {}

    tx_amount = abs(float(transaction.get("amount", 0)))
    tx_label = (transaction.get("label", "") + " " + transaction.get("description", "")).strip()
    tx_date_str = transaction.get("date", "")

    # --- Critère 1 : Montant (40 pts) ---
    loyer_total = locataire.loyer_mensuel + (locataire.charges or 0)
    difference = abs(tx_amount - loyer_total)
    pct = difference / loyer_total if loyer_total > 0 else 1

    if pct <= 0.02:
        score += 40
        details["montant"] = f"exact ({tx_amount}€ / attendu {loyer_total}€)"
    elif pct <= 0.05:
        score += 25
        details["montant"] = f"proche (écart {difference:.0f}€)"
    elif pct <= 0.10:
        score += 10
        details["montant"] = f"approximatif (écart {difference:.0f}€)"
    else:
        details["montant"] = f"différent (écart {difference:.0f}€)"

    # --- Critère 2 : Nom dans le libellé (35 pts) ---
    tx_norm = normalize_name(tx_label)
    nom_norm = normalize_name(locataire.nom)
    prenom_norm = normalize_name(locataire.prenom or "")

    nom_ok = bool(nom_norm and nom_norm in tx_norm)
    prenom_ok = bool(prenom_norm and prenom_norm in tx_norm)

    if nom_ok and prenom_ok:
        score += 35
        details["nom"] = "nom + prénom trouvés"
    elif nom_ok:
        score += 25
        details["nom"] = "nom trouvé"
    elif prenom_ok:
        score += 10
        details["nom"] = "prénom seul trouvé"
    else:
        details["nom"] = "aucun nom trouvé"

    # --- Critère 3 : Date proche de l'échéance (15 pts) ---
    try:
        tx_date = date.fromisoformat(tx_date_str)
        jour_echeance = min(locataire.jour_echeance or 5, 28)
        echeance = date(tx_date.year, tx_date.month, jour_echeance)
        jours_ecart = abs((tx_date - echeance).days)

        if jours_ecart <= 3:
            score += 15
            details["date"] = f"proche échéance ({jours_ecart}j)"
        elif jours_ecart <= 7:
            score += 10
            details["date"] = f"dans la semaine ({jours_ecart}j)"
        elif jours_ecart <= 15:
            score += 5
            details["date"] = f"même mois ({jours_ecart}j)"
        else:
            details["date"] = f"éloigné ({jours_ecart}j)"
    except (ValueError, TypeError):
        details["date"] = "date invalide"

    # --- Critère 4 : IBAN émetteur connu (10 pts) ---
    tx_iban = transaction.get("iban_sender", "")
    if tx_iban and locataire.iban and tx_iban.replace(" ", "") == locataire.iban.replace(" ", ""):
        score += 10
        details["iban"] = "IBAN connu"
    else:
        details["iban"] = "IBAN non vérifié"

    return score, details


async def match_transaction_to_payment(
    transaction: Dict[str, Any],
    bailleur_id: int
) -> Optional[Dict[str, Any]]:
    """
    Tente de matcher une transaction Bridge avec un paiement locataire.

    Retourne les détails du match ou None si aucun match satisfaisant.
    """

    # Ignorer les débits (argent sorti)
    tx_amount = float(transaction.get("amount", 0))
    if tx_amount <= 0:
        return None

    tx_id = str(transaction.get("id", ""))

    db = SessionLocal()
    try:
        # Vérifier que la transaction n'est pas déjà traitée
        deja_traite = db.query(Paiement).filter(
            Paiement.transaction_id == tx_id
        ).first()

        if deja_traite:
            logger.info(f"Transaction {tx_id} déjà traitée (paiement #{deja_traite.id})")
            return None

        # Identifier le mois de la transaction
        tx_date_str = transaction.get("date", "")
        try:
            tx_date = date.fromisoformat(tx_date_str)
            mois_tx, annee_tx = tx_date.month, tx_date.year
        except (ValueError, TypeError):
            mois_tx = datetime.utcnow().month
            annee_tx = datetime.utcnow().year

        # Récupérer les locataires actifs
        locataires = db.query(Locataire).filter(
            Locataire.bailleur_id == bailleur_id,
            Locataire.actif == True
        ).all()

        if not locataires:
            logger.warning(f"Bailleur {bailleur_id} : aucun locataire actif")
            return None

        # Calculer les scores pour chaque candidat
        meilleur_score = 0
        meilleur_locataire = None
        meilleur_paiement = None
        meilleurs_details = {}

        for locataire in locataires:
            paiement = db.query(Paiement).filter(
                Paiement.locataire_id == locataire.id,
                Paiement.mois == mois_tx,
                Paiement.annee == annee_tx,
                Paiement.statut.in_([StatutPaiement.IMPAYE, StatutPaiement.PARTIEL])
            ).first()

            if not paiement:
                continue

            score, details = calculate_matching_score(transaction, locataire, paiement)
            logger.info(
                f"Score {locataire.prenom} {locataire.nom} "
                f"vs tx {tx_id} : {score}/100 — {details}"
            )

            if score > meilleur_score:
                meilleur_score = score
                meilleur_locataire = locataire
                meilleur_paiement = paiement
                meilleurs_details = details

        # Aucun match satisfaisant
        if meilleur_score < SEUIL_CONFIANCE:
            logger.warning(
                f"Pas de match pour transaction {tx_id} "
                f"(meilleur score : {meilleur_score}/100)"
            )
            return {
                "matched": False,
                "transaction_id": tx_id,
                "score": meilleur_score,
                "raison": "Score insuffisant — vérification manuelle requise"
            }

        # Match trouvé — mettre à jour le paiement
        auto_valide = meilleur_score >= SEUIL_AUTO

        meilleur_paiement.montant_paye = abs(tx_amount)
        meilleur_paiement.date_paiement = datetime.utcnow()
        meilleur_paiement.transaction_id = tx_id
        meilleur_paiement.nom_emetteur = transaction.get("label", "")[:100]
        meilleur_paiement.iban_emetteur = transaction.get("iban_sender", "")[:34]
        meilleur_paiement.score_confiance = meilleur_score
        meilleur_paiement.valide_manuellement = False

        # Statut selon le montant payé
        loyer_total = meilleur_locataire.loyer_mensuel + (meilleur_locataire.charges or 0)
        if abs(tx_amount) >= loyer_total * 0.98:
            meilleur_paiement.statut = StatutPaiement.PAYE
        else:
            meilleur_paiement.statut = StatutPaiement.PARTIEL

        db.commit()
        db.refresh(meilleur_paiement)

        logger.info(
            f"Match confirmé : tx {tx_id} → "
            f"{meilleur_locataire.prenom} {meilleur_locataire.nom} "
            f"(score: {meilleur_score}/100, auto: {auto_valide})"
        )

        # Déclencher les notifications (bailleur + locataire)
        await trigger_payment_received(meilleur_paiement)

        return {
            "matched": True,
            "transaction_id": tx_id,
            "paiement_id": meilleur_paiement.id,
            "locataire_id": meilleur_locataire.id,
            "locataire_nom": f"{meilleur_locataire.prenom} {meilleur_locataire.nom}",
            "montant": abs(tx_amount),
            "statut": meilleur_paiement.statut.value,
            "score_confiance": meilleur_score,
            "auto_valide": auto_valide,
            "details_matching": meilleurs_details
        }

    except Exception as e:
        db.rollback()
        logger.error(f"Erreur matching transaction {tx_id}: {e}", exc_info=True)
        raise

    finally:
        db.close()
