"""
Tâches planifiées — Rappels automatiques de loyer
Exécuté chaque jour à 9h00 par le scheduler.

Scénarios gérés :
  J-3  → rappel amical         (WhatsApp + Email)
  J+0  → rappel jour J         (WhatsApp + Email)
  J+5  → 1ère relance          (WhatsApp + Email + notif bailleur)
  J+15 → relance ferme         (WhatsApp + Email + notif bailleur)

Email : locataire en To, bailleur en Cc (si les adresses sont renseignées).
"""

import calendar
import logging
from datetime import date

from app.database import SessionLocal
from app.models import Bailleur, Locataire, Paiement, StatutPaiement

logger = logging.getLogger(__name__)

NOMS_MOIS = [
    "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
    "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
]


async def check_payment_reminders():
    """
    Point d'entrée principal du scheduler.
    Parcourt tous les locataires actifs et envoie les rappels appropriés.
    """
    from app.services.whatsapp_service import WhatsAppService
    from app.services.email_service import EmailService

    whatsapp = WhatsAppService()
    email = EmailService()
    db = SessionLocal()
    today = date.today()
    mois = today.month
    annee = today.year
    mois_label = NOMS_MOIS[mois - 1]

    logger.info(f"🔔 Rappels loyer — {today.strftime('%d/%m/%Y')}")

    nb_rappels = 0
    nb_relances = 0

    try:
        locataires = db.query(Locataire).filter(Locataire.actif == True).all()

        for loc in locataires:
            if not loc.telephone:
                continue

            # ── S'assurer que le paiement du mois existe ──────────────────
            paiement = db.query(Paiement).filter(
                Paiement.locataire_id == loc.id,
                Paiement.mois == mois,
                Paiement.annee == annee,
            ).first()

            if not paiement:
                paiement = Paiement(
                    locataire_id=loc.id,
                    mois=mois,
                    annee=annee,
                    montant_du=loc.loyer_mensuel,
                    montant_paye=0.0,
                    statut=StatutPaiement.IMPAYE,
                )
                db.add(paiement)
                db.commit()
                db.refresh(paiement)

            if paiement.statut == StatutPaiement.PAYE:
                continue

            # ── Calculer les jours par rapport à l'échéance ───────────────
            jour_ech = min(
                loc.jour_echeance,
                calendar.monthrange(today.year, today.month)[1],
            )
            try:
                echeance = today.replace(day=jour_ech)
            except ValueError:
                echeance = today.replace(day=28)

            jours_diff = (today - echeance).days  # <0 avant, >0 après
            bailleur = loc.bailleur
            cc = bailleur.email if bailleur else None

            if jours_diff == -3:
                _rappel_j_moins_3(whatsapp, email, loc, paiement, mois_label, annee, cc)
                nb_rappels += 1

            elif jours_diff == 0:
                _rappel_j0(whatsapp, email, loc, paiement, mois_label, annee, cc)
                nb_rappels += 1

            elif jours_diff == 5:
                _relance_j5(whatsapp, email, loc, paiement, mois_label, annee, cc)
                _notifier_bailleur(whatsapp, bailleur, loc, paiement, 5, mois_label)
                nb_relances += 1

            elif jours_diff == 15:
                _relance_j15(whatsapp, email, loc, paiement, mois_label, annee, cc)
                _notifier_bailleur(whatsapp, bailleur, loc, paiement, 15, mois_label)
                nb_relances += 1

        logger.info(
            f"✅ Rappels terminés : {nb_rappels} rappels, {nb_relances} relances"
        )

    except Exception as e:
        logger.error(f"❌ Erreur check_payment_reminders : {e}", exc_info=True)
    finally:
        db.close()


# ── Helpers email ─────────────────────────────────────────────────────────────

def _send_email_rappel(
    email_service,
    loc,
    subject: str,
    body: str,
    cc: str = None,
):
    """Envoie le rappel par email si le locataire a une adresse."""
    if not loc.email:
        return
    try:
        result = email_service.send_email(loc.email, subject, body)
        # Twilio SendGrid / SMTP ne supporte pas nativement le CC via send_email()
        # On réutilise send_email_with_file avec body seulement (pas de PJ) en passant cc
        if cc:
            result = email_service.send_email_with_file(
                to=loc.email,
                subject=subject,
                body=body,
                file_bytes=None,
                filename=None,
                cc=cc,
            )
        if result.get("success"):
            logger.info(f"Email rappel → {loc.email}" + (f" (cc: {cc})" if cc else ""))
        else:
            logger.warning(f"Email rappel non envoyé : {result.get('message')}")
    except Exception as e:
        logger.error(f"Erreur email rappel locataire {loc.id} : {e}")


# ── Messages WhatsApp + Email ─────────────────────────────────────────────────

def _rappel_j_moins_3(whatsapp, email_service, loc, paiement, mois_label, annee, cc):
    nom_complet = f"{loc.prenom} {loc.nom}"
    montant = paiement.montant_du

    # WhatsApp
    try:
        msg = (
            f"📅 Bonjour {loc.prenom} !\n\n"
            f"Petit rappel amical : votre loyer de *{montant:.0f}€* "
            f"pour {mois_label} {annee} est à régler dans *3 jours* "
            f"(le {loc.jour_echeance} du mois).\n\n"
            f"Si vous avez déjà effectué le virement, ignorez ce message 😊\n\n"
            f"— *George* 🤖"
        )
        whatsapp.send_message(loc.telephone, msg)
        logger.info(f"WhatsApp rappel J-3 → {nom_complet}")
    except Exception as e:
        logger.error(f"Erreur WhatsApp J-3 locataire {loc.id} : {e}")

    # Email
    subject = f"Rappel loyer — {mois_label} {annee}"
    body = (
        f"Bonjour {loc.prenom},\n\n"
        f"Ceci est un rappel amical : votre loyer de {montant:.0f} EUR "
        f"pour {mois_label} {annee} est à régler dans 3 jours "
        f"(le {loc.jour_echeance} du mois).\n\n"
        f"Si vous avez déjà effectué le virement, ignorez ce message.\n\n"
        f"Cordialement,\nLoyer Bot"
    )
    _send_email_rappel(email_service, loc, subject, body, cc)


def _rappel_j0(whatsapp, email_service, loc, paiement, mois_label, annee, cc):
    nom_complet = f"{loc.prenom} {loc.nom}"
    montant = paiement.montant_du

    # WhatsApp
    try:
        msg = (
            f"📅 Bonjour {loc.prenom},\n\n"
            f"C'est aujourd'hui la date d'échéance de votre loyer de "
            f"*{montant:.0f}€* pour {mois_label} {annee}.\n\n"
            f"Merci de procéder au règlement si ce n'est pas encore fait.\n\n"
            f"— *George* 🤖"
        )
        whatsapp.send_message(loc.telephone, msg)
        logger.info(f"WhatsApp rappel J+0 → {nom_complet}")
    except Exception as e:
        logger.error(f"Erreur WhatsApp J+0 locataire {loc.id} : {e}")

    # Email
    subject = f"Échéance de loyer — {mois_label} {annee}"
    body = (
        f"Bonjour {loc.prenom},\n\n"
        f"C'est aujourd'hui la date d'échéance de votre loyer de "
        f"{montant:.0f} EUR pour {mois_label} {annee}.\n\n"
        f"Merci de procéder au règlement si ce n'est pas encore fait.\n\n"
        f"Cordialement,\nLoyer Bot"
    )
    _send_email_rappel(email_service, loc, subject, body, cc)


def _relance_j5(whatsapp, email_service, loc, paiement, mois_label, annee, cc):
    nom_complet = f"{loc.prenom} {loc.nom}"
    restant = paiement.montant_du - paiement.montant_paye

    # WhatsApp
    try:
        msg = (
            f"⚠️ Bonjour {loc.prenom},\n\n"
            f"Votre loyer de *{restant:.0f}€* pour {mois_label} {annee} "
            f"n'a pas encore été reçu (*5 jours de retard*).\n\n"
            f"Merci de régulariser au plus vite ou de nous contacter "
            f"si vous rencontrez des difficultés.\n\n"
            f"— *George* 🤖"
        )
        whatsapp.send_message(loc.telephone, msg)
        logger.info(f"WhatsApp relance J+5 → {nom_complet}")
    except Exception as e:
        logger.error(f"Erreur WhatsApp J+5 locataire {loc.id} : {e}")

    # Email
    subject = f"Loyer en retard — {mois_label} {annee} (5 jours)"
    body = (
        f"Bonjour {loc.prenom},\n\n"
        f"Votre loyer de {restant:.0f} EUR pour {mois_label} {annee} "
        f"n'a pas encore été reçu (5 jours de retard).\n\n"
        f"Merci de régulariser votre situation dès que possible "
        f"ou de nous contacter si vous rencontrez des difficultés.\n\n"
        f"Cordialement,\nLoyer Bot"
    )
    _send_email_rappel(email_service, loc, subject, body, cc)


def _relance_j15(whatsapp, email_service, loc, paiement, mois_label, annee, cc):
    nom_complet = f"{loc.prenom} {loc.nom}"
    restant = paiement.montant_du - paiement.montant_paye

    # WhatsApp
    try:
        msg = (
            f"🚨 Bonjour {loc.prenom},\n\n"
            f"Votre loyer de *{restant:.0f}€* pour {mois_label} {annee} "
            f"est en retard de *15 jours*.\n\n"
            f"Sans régularisation de votre part, votre bailleur sera "
            f"contraint d'engager les démarches nécessaires.\n\n"
            f"Contactez-nous immédiatement pour trouver une solution.\n\n"
            f"— *George* 🤖"
        )
        whatsapp.send_message(loc.telephone, msg)
        logger.info(f"WhatsApp relance J+15 → {nom_complet}")
    except Exception as e:
        logger.error(f"Erreur WhatsApp J+15 locataire {loc.id} : {e}")

    # Email
    subject = f"URGENT — Loyer impayé {mois_label} {annee} (15 jours de retard)"
    body = (
        f"Bonjour {loc.prenom},\n\n"
        f"Votre loyer de {restant:.0f} EUR pour {mois_label} {annee} "
        f"est en retard de 15 jours.\n\n"
        f"Sans régularisation de votre part dans les meilleurs délais, "
        f"votre bailleur sera contraint d'engager les démarches nécessaires.\n\n"
        f"Contactez-nous immédiatement pour trouver une solution.\n\n"
        f"Cordialement,\nLoyer Bot"
    )
    _send_email_rappel(email_service, loc, subject, body, cc)


async def send_monthly_summary():
    """
    Envoyé le 1er de chaque mois à 8h00.
    Pour chaque bailleur actif ayant au moins 1 locataire actif,
    envoie un bilan WhatsApp des paiements du mois précédent.
    """
    from app.services.whatsapp_service import WhatsAppService

    whatsapp = WhatsAppService()
    db = SessionLocal()
    today = date.today()

    # Résumé du mois qui vient de se terminer
    if today.month == 1:
        mois_resume = 12
        annee_resume = today.year - 1
    else:
        mois_resume = today.month - 1
        annee_resume = today.year

    mois_label = NOMS_MOIS[mois_resume - 1]
    logger.info(f"📊 Résumé mensuel — {mois_label} {annee_resume}")

    nb_envoyes = 0

    try:
        bailleurs = db.query(Bailleur).filter(Bailleur.actif == True).all()

        for bailleur in bailleurs:
            if not bailleur.telephone:
                continue

            locataires = db.query(Locataire).filter(
                Locataire.bailleur_id == bailleur.id,
                Locataire.actif == True,
            ).all()

            if not locataires:
                continue

            paiements = db.query(Paiement).join(Locataire).filter(
                Locataire.bailleur_id == bailleur.id,
                Paiement.mois == mois_resume,
                Paiement.annee == annee_resume,
            ).all()

            nb_payes = sum(1 for p in paiements if p.statut == StatutPaiement.PAYE)
            nb_partiels = sum(1 for p in paiements if p.statut == StatutPaiement.PARTIEL)
            nb_impayes = sum(1 for p in paiements if p.statut == StatutPaiement.IMPAYE)
            total_du = sum(p.montant_du for p in paiements)
            total_encaisse = sum(p.montant_paye for p in paiements)
            restant = total_du - total_encaisse

            msg = (
                f"📊 *Bilan mensuel — {mois_label} {annee_resume}*\n\n"
                f"Locataires actifs : *{len(locataires)}*\n"
                f"✅ Payés : *{nb_payes}*\n"
            )
            if nb_partiels:
                msg += f"⚠️ Partiels : *{nb_partiels}*\n"
            msg += (
                f"❌ Impayés : *{nb_impayes}*\n\n"
                f"Encaissé : *{total_encaisse:.0f}€* / {total_du:.0f}€\n"
            )
            if restant > 0:
                msg += f"Reste à encaisser : *{restant:.0f}€*\n"

            # Détail des non-payés
            non_payes = [p for p in paiements if p.statut != StatutPaiement.PAYE]
            if non_payes:
                msg += "\nDétail :\n"
                for p in non_payes:
                    loc = p.locataire
                    restant_loc = p.montant_du - p.montant_paye
                    statut_emoji = "⚠️" if p.statut == StatutPaiement.PARTIEL else "❌"
                    msg += f"  {statut_emoji} {loc.prenom} {loc.nom} — *{restant_loc:.0f}€* restant\n"

            msg += "\n— *George* 🤖"

            try:
                whatsapp.send_message(bailleur.telephone, msg)
                logger.info(f"Résumé mensuel → bailleur {bailleur.nom}")
                nb_envoyes += 1
            except Exception as e:
                logger.error(f"Erreur résumé bailleur {bailleur.id} : {e}")

        logger.info(f"✅ Résumés mensuels envoyés : {nb_envoyes} bailleur(s)")

    except Exception as e:
        logger.error(f"❌ Erreur send_monthly_summary : {e}", exc_info=True)
    finally:
        db.close()


def _notifier_bailleur(whatsapp, bailleur, loc, paiement, jours_retard, mois_label):
    if not bailleur or not bailleur.telephone:
        return
    try:
        restant = paiement.montant_du - paiement.montant_paye
        emoji = "⚠️" if jours_retard < 10 else "🚨"
        msg = (
            f"{emoji} *Impayé — J+{jours_retard}*\n\n"
            f"Locataire : {loc.prenom} {loc.nom}\n"
            f"Logement : {loc.appartement or loc.adresse}\n"
            f"Montant restant : *{restant:.0f}€* ({mois_label})\n\n"
            f"Une relance automatique a été envoyée au locataire.\n\n"
            f"— *George* 🤖"
        )
        whatsapp.send_message(bailleur.telephone, msg)
        logger.info(
            f"Notification bailleur {bailleur.nom} — impayé {loc.nom} J+{jours_retard}"
        )
    except Exception as e:
        logger.error(f"Erreur notification bailleur {bailleur.id} : {e}")
