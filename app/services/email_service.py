"""
Service Email - SendGrid ou SMTP Gmail avec pièce jointe PDF
"""

from app.config import settings
import logging
import io
import os
from datetime import date

logger = logging.getLogger(__name__)


class EmailService:

    def __init__(self):
        self.sendgrid_key = settings.SENDGRID_API_KEY
        self.from_email = settings.SENDGRID_FROM_EMAIL
        self.smtp_user = settings.SMTP_USER
        self.smtp_password = settings.SMTP_PASSWORD

    def is_configured(self) -> bool:
        return bool(self.sendgrid_key or (self.smtp_user and self.smtp_password))

    def send_email(self, to: str, subject: str, body: str) -> dict:
        if self.sendgrid_key:
            return self._send_sendgrid(to, subject, body)
        elif self.smtp_user and self.smtp_password:
            return self._send_smtp(to, subject, body)
        else:
            logger.warning("Email non configuré (ni SendGrid ni SMTP)")
            return {"success": False, "message": "Email non configuré"}

    def send_email_with_pdf(self, to: str, subject: str, body: str, pdf_bytes: bytes, pdf_filename: str, cc: str = None) -> dict:
        """Envoie un email avec un PDF en pièce jointe"""
        return self.send_email_with_file(to, subject, body, pdf_bytes, pdf_filename, mime_subtype="pdf", cc=cc)

    def send_email_with_file(self, to: str, subject: str, body: str,
                              file_bytes: bytes, filename: str,
                              mime_subtype: str = "octet-stream",
                              cc: str = None) -> dict:
        """Envoie un email avec une pièce jointe générique (PDF, Excel, etc.)"""
        if self.sendgrid_key:
            return self._send_sendgrid_with_file(to, subject, body, file_bytes, filename, mime_subtype=mime_subtype, cc=cc)
        elif self.smtp_user and self.smtp_password:
            return self._send_smtp_with_file(to, subject, body, file_bytes, filename, mime_subtype=mime_subtype, cc=cc)
        else:
            logger.warning("Email non configuré (ni SendGrid ni SMTP)")
            return {"success": False, "message": "Email non configuré"}

    def generate_receipt_pdf(self, paiement_data: dict, signature_path: str = None) -> bytes:
        """Génère une quittance de loyer en PDF"""
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=15)

        # En-tête
        pdf.set_font("Helvetica", "B", 20)
        pdf.set_fill_color(41, 128, 185)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 15, "QUITTANCE DE LOYER", align="C", fill=True, new_x="LMARGIN", new_y="NEXT")

        pdf.ln(8)

        # Infos document
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(120, 120, 120)
        pdf.cell(0, 6, f"Document généré le {date.today().strftime('%d/%m/%Y')}", align="R", new_x="LMARGIN", new_y="NEXT")

        pdf.ln(8)

        # Bloc principal
        pdf.set_draw_color(200, 200, 200)
        pdf.set_fill_color(248, 249, 250)
        pdf.rect(10, pdf.get_y(), 190, 60, style="FD")

        pdf.set_xy(15, pdf.get_y() + 5)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(41, 128, 185)
        pdf.cell(0, 8, "INFORMATIONS DU PAIEMENT", new_x="LMARGIN", new_y="NEXT")
        pdf.set_x(15)

        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(50, 50, 50)

        lignes = [
            ("Locataire", paiement_data.get("locataire", "")),
            ("Période", f"{paiement_data.get('mois', '')} {paiement_data.get('annee', '')}"),
            ("Montant du loyer", f"{paiement_data.get('montant', '')} EUR"),
            ("Statut", "Payé"),
        ]
        if paiement_data.get("adresse"):
            lignes.insert(1, ("Adresse", paiement_data["adresse"]))

        for label, valeur in lignes:
            pdf.set_x(15)
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(55, 8, f"{label} :")
            pdf.set_font("Helvetica", "", 11)
            pdf.cell(0, 8, str(valeur), new_x="LMARGIN", new_y="NEXT")

        pdf.ln(15)

        # Attestation
        pdf.set_font("Helvetica", "I", 11)
        pdf.set_text_color(80, 80, 80)
        locataire = paiement_data.get("locataire", "")
        montant = paiement_data.get("montant", "")
        mois = paiement_data.get("mois", "")
        annee = paiement_data.get("annee", "")
        texte = (
            f"Je soussigné certifie avoir reçu de {locataire} la somme de "
            f"{montant} EUR au titre du loyer du mois de {mois} {annee}, "
            f"quittance régulière et définitive."
        )
        pdf.multi_cell(0, 7, texte)

        pdf.ln(15)

        # Signature
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(0, 8, f"Fait le {date.today().strftime('%d/%m/%Y')}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)
        if signature_path and os.path.exists(signature_path):
            pdf.image(signature_path, x=15, w=40)
        else:
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(0, 8, "Signature du bailleur", new_x="LMARGIN", new_y="NEXT")

        # Pied de page
        pdf.set_y(-20)
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(150, 150, 150)
        pdf.cell(0, 6, "Document généré automatiquement par Loyer Bot", align="C")

        return bytes(pdf.output())

    def _send_sendgrid(self, to: str, subject: str, body: str) -> dict:
        try:
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail
            message = Mail(
                from_email=self.from_email,
                to_emails=to,
                subject=subject,
                plain_text_content=body
            )
            sg = SendGridAPIClient(self.sendgrid_key)
            response = sg.send(message)
            logger.info(f"SendGrid OK → {to} (status {response.status_code})")
            return {"success": True, "to": to}
        except Exception as e:
            logger.error(f"Erreur SendGrid : {e}")
            return {"success": False, "message": str(e)}

    def _send_sendgrid_with_pdf(self, to: str, subject: str, body: str, pdf_bytes: bytes, pdf_filename: str, cc: str = None) -> dict:
        return self._send_sendgrid_with_file(to, subject, body, pdf_bytes, pdf_filename, mime_subtype="pdf", cc=cc)

    def _send_sendgrid_with_file(self, to: str, subject: str, body: str,
                                  file_bytes: bytes, filename: str,
                                  mime_subtype: str = "octet-stream",
                                  cc: str = None) -> dict:
        try:
            import base64
            from sendgrid import SendGridAPIClient
            from sendgrid.helpers.mail import Mail, Attachment, FileContent, FileName, FileType, Disposition, Cc
            message = Mail(from_email=self.from_email, to_emails=to, subject=subject, plain_text_content=body)
            if cc:
                message.cc = Cc(cc)
            if file_bytes and filename:
                content_type = f"application/{mime_subtype}"
                attachment = Attachment(
                    FileContent(base64.b64encode(file_bytes).decode()),
                    FileName(filename),
                    FileType(content_type),
                    Disposition("attachment")
                )
                message.attachment = attachment
            sg = SendGridAPIClient(self.sendgrid_key)
            response = sg.send(message)
            logger.info(f"SendGrid file OK → {to}" + (f" (cc: {cc})" if cc else "") + f" (status {response.status_code})")
            return {"success": True, "to": to}
        except Exception as e:
            logger.error(f"Erreur SendGrid file : {e}")
            return {"success": False, "message": str(e)}

    def _send_smtp(self, to: str, subject: str, body: str) -> dict:
        return self._send_smtp_with_file(to, subject, body, None, None)

    def _send_smtp_with_pdf(self, to: str, subject: str, body: str, pdf_bytes: bytes | None, pdf_filename: str | None, cc: str = None) -> dict:
        return self._send_smtp_with_file(to, subject, body, pdf_bytes, pdf_filename, mime_subtype="pdf", cc=cc)

    def _send_smtp_with_file(self, to: str, subject: str, body: str,
                              file_bytes: bytes | None, filename: str | None,
                              mime_subtype: str = "octet-stream",
                              cc: str = None) -> dict:
        try:
            import smtplib
            from email.mime.text import MIMEText
            from email.mime.multipart import MIMEMultipart
            from email.mime.application import MIMEApplication

            msg = MIMEMultipart()
            msg["From"] = self.smtp_user
            msg["To"] = to
            msg["Subject"] = subject
            if cc:
                msg["Cc"] = cc
            msg.attach(MIMEText(body, "plain", "utf-8"))

            if file_bytes and filename:
                part = MIMEApplication(file_bytes, _subtype=mime_subtype)
                part.add_header("Content-Disposition", "attachment", filename=filename)
                msg.attach(part)

            recipients = [to] + ([cc] if cc else [])
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(self.smtp_user, self.smtp_password)
                server.sendmail(self.smtp_user, recipients, msg.as_string())

            logger.info(f"SMTP Gmail OK → {to}" + (f" (cc: {cc})" if cc else "") + (f" + {filename}" if filename else ""))
            return {"success": True, "to": to}
        except Exception as e:
            logger.error(f"Erreur SMTP : {e}")
            return {"success": False, "message": str(e)}

    def send_excel(self, to: str, excel_bytes: bytes, filename: str, bailleur_nom: str) -> dict:
        """Envoie le fichier Excel de synthèse au bailleur"""
        subject = f"Votre bilan gestion locative — {filename.replace('.xlsx', '').replace('_', ' ')}"
        body = f"""Bonjour {bailleur_nom},

Veuillez trouver ci-joint votre fichier Excel de synthèse de gestion locative.

Ce fichier contient :
- Tableau de bord (synthèse + bilan mensuel et annuel)
- Liste complète de vos locataires
- Historique de tous les paiements
- Bilan par locataire (taux de recouvrement)

Cordialement,
Loyer Bot"""
        mime = "vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        return self.send_email_with_file(to, subject, body, excel_bytes, filename, mime_subtype=mime)

    def send_welcome_bailleur(self, to: str, nom: str) -> dict:
        subject = "Bienvenue sur Loyer Bot"
        body = f"""Bonjour {nom},

Votre compte Loyer Bot a été créé avec succès !

Vous pouvez désormais gérer vos locataires directement via WhatsApp.

Cordialement,
L'équipe Loyer Bot"""
        return self.send_email(to, subject, body)

    def send_receipt(self, to: str, paiement_data: dict, cc_email: str = None) -> dict:
        mois = paiement_data.get("mois")
        annee = paiement_data.get("annee")
        locataire = paiement_data.get("locataire")
        montant = paiement_data.get("montant")
        signature_path = paiement_data.get("signature_path")

        subject = f"Quittance de loyer - {mois} {annee}"
        body = f"""Bonjour {locataire},

Veuillez trouver ci-joint votre quittance de loyer pour {mois} {annee}.

Montant : {montant} EUR
Statut  : Payé

Cordialement,
Loyer Bot"""

        pdf_bytes = self.generate_receipt_pdf(paiement_data, signature_path=signature_path)
        pdf_filename = f"quittance_{mois}_{annee}_{locataire.replace(' ', '_')}.pdf"

        return self.send_email_with_pdf(to, subject, body, pdf_bytes, pdf_filename, cc=cc_email)

    def generate_lease_pdf(self, locataire_data: dict, signature_path: str = None) -> bytes:
        """Génère un contrat de bail en PDF avec design professionnel."""
        from fpdf import FPDF

        today_str = date.today().strftime("%d/%m/%Y")
        bailleur_nom = locataire_data.get("bailleur_nom", "")
        locataire_nom = (
            f"{locataire_data.get('prenom', '')} {locataire_data.get('nom', '')}".strip()
        )

        pdf = FPDF()
        pdf.set_margins(15, 15, 15)
        pdf.add_page()
        pdf.set_auto_page_break(auto=True, margin=22)

        # ── En-tête ────────────────────────────────────────────────────────────
        pdf.set_font("Helvetica", "B", 18)
        pdf.set_fill_color(41, 128, 185)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(0, 16, "CONTRAT DE BAIL D'HABITATION", align="C", fill=True,
                 new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("Helvetica", "", 9)
        pdf.set_fill_color(240, 245, 250)
        pdf.set_text_color(80, 80, 80)
        pdf.cell(0, 7,
                 f"  Bailleur : {bailleur_nom}   |   Locataire : {locataire_nom}   |   {today_str}",
                 fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(6)

        # ── Helpers ────────────────────────────────────────────────────────────
        def section_title(titre):
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_fill_color(220, 235, 248)
            pdf.set_text_color(30, 90, 160)
            pdf.set_draw_color(41, 128, 185)
            pdf.set_line_width(0.1)
            pdf.cell(0, 8, f"  {titre}", fill=True, border="LB",
                     new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)

        def ligne(label, valeur):
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(41, 128, 185)
            pdf.set_x(15)
            pdf.cell(55, 7, f"{label} :")
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(40, 40, 40)
            pdf.multi_cell(120, 7, str(valeur))

        def corps(texte):
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(40, 40, 40)
            pdf.set_x(15)
            pdf.multi_cell(180, 6, texte, align="J")
            pdf.ln(1)

        # ── Parties ────────────────────────────────────────────────────────────
        section_title("ENTRE LES SOUSSIGNES")
        ligne("Bailleur", bailleur_nom)
        pdf.ln(2)
        ligne("Locataire", locataire_nom)
        if locataire_data.get("telephone"):
            ligne("Telephone", locataire_data["telephone"])
        if locataire_data.get("email"):
            ligne("Email", locataire_data["email"])
        pdf.ln(4)

        # ── Article 1 ──────────────────────────────────────────────────────────
        section_title("Article 1 - OBJET DU CONTRAT")
        corps("Le Bailleur loue au Locataire, qui accepte, les locaux a usage d'habitation suivants :")
        ligne("Adresse", locataire_data.get("adresse", ""))
        if locataire_data.get("appartement"):
            ligne("Appartement", locataire_data["appartement"])
        if locataire_data.get("surface"):
            ligne("Surface", f"{locataire_data['surface']} m2")
        pdf.ln(4)

        # ── Article 2 ──────────────────────────────────────────────────────────
        section_title("Article 2 - DUREE DU BAIL")
        duree = locataire_data.get("duree_bail_mois", 36)
        date_debut = locataire_data.get("date_debut_bail", today_str)
        corps(
            f"Le present bail est consenti pour une duree de {duree} mois, "
            f"prenant effet a compter du {date_debut}."
        )
        pdf.ln(4)

        # ── Article 3 ──────────────────────────────────────────────────────────
        section_title("Article 3 - LOYER ET CONDITIONS FINANCIERES")
        loyer = locataire_data.get("loyer_mensuel", 0)
        charges = locataire_data.get("charges", 0)
        depot = locataire_data.get("depot_garantie", "")
        echeance = locataire_data.get("jour_echeance", 5)
        ligne("Loyer mensuel", f"{loyer} EUR")
        ligne("Charges mensuelles", f"{charges} EUR")
        ligne("Total mensuel", f"{round(float(loyer) + float(charges), 2)} EUR")
        if depot:
            ligne("Depot de garantie", f"{depot} EUR")
        ligne("Echeance de paiement", f"Le {echeance} de chaque mois")
        pdf.ln(4)

        # ── Article 4 ──────────────────────────────────────────────────────────
        section_title("Article 4 - OBLIGATIONS DU LOCATAIRE")
        obligations = [
            "Payer le loyer et les charges aux echeances convenues ;",
            "User paisiblement des locaux loues ;",
            "Repondre des degradations survenues pendant la duree du bail ;",
            "Ne pas transformer les lieux sans accord ecrit du Bailleur ;",
            "Souscrire une assurance habitation et en justifier a la demande du Bailleur.",
        ]
        for obl in obligations:
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(40, 40, 40)
            pdf.set_x(18)
            pdf.multi_cell(177, 6, f"- {obl}", align="J")
        pdf.ln(6)

        # ── Garant (optionnel) ─────────────────────────────────────────────────
        if locataire_data.get("garant_type"):
            section_title("GARANT")
            ligne("Type de garant", locataire_data["garant_type"])
            if locataire_data["garant_type"] == "VISALE":
                if locataire_data.get("garant_visale_numero"):
                    ligne("Numero VISALE", locataire_data["garant_visale_numero"])
                if locataire_data.get("garant_visale_date_validite"):
                    ligne("Date de validite", locataire_data["garant_visale_date_validite"])
            else:
                if locataire_data.get("garant_nom"):
                    ligne("Nom du garant", locataire_data["garant_nom"])
                if locataire_data.get("garant_telephone"):
                    ligne("Telephone", locataire_data["garant_telephone"])
                if locataire_data.get("garant_adresse"):
                    ligne("Adresse", locataire_data["garant_adresse"])
                if locataire_data.get("garant_lien"):
                    ligne("Lien avec locataire", locataire_data["garant_lien"])
                if locataire_data.get("garant_revenus"):
                    ligne("Revenus mensuels", f"{locataire_data['garant_revenus']} EUR")
            pdf.ln(4)

        # ── Signatures ────────────────────────────────────────────────────────
        section_title("SIGNATURES")
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(50, 50, 50)
        pdf.cell(0, 7, f"Fait le {today_str}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)

        pdf.set_font("Helvetica", "B", 10)
        pdf.set_x(15)
        pdf.cell(85, 7, "Signature du Bailleur :")
        pdf.set_x(110)
        pdf.cell(85, 7, "Signature du Locataire :", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)

        if signature_path and os.path.exists(signature_path):
            pdf.image(signature_path, x=15, y=pdf.get_y(), w=40)
            pdf.ln(22)
        else:
            pdf.set_x(15)
            pdf.set_font("Helvetica", "", 9)
            pdf.set_text_color(150, 150, 150)
            pdf.set_fill_color(250, 250, 250)
            pdf.cell(85, 22, "(signature bailleur)", border=1, align="C", fill=True)
            pdf.set_x(110)
            pdf.cell(85, 22, "(signature locataire)", border=1, align="C", fill=True,
                     new_x="LMARGIN", new_y="NEXT")

        # ── Pied de page ──────────────────────────────────────────────────────
        pdf.set_y(-15)
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(160, 160, 160)
        pdf.cell(0, 6, "Document genere par Loyer Bot  |  Confidentiel", align="C")

        return bytes(pdf.output())

    def send_lease(self, locataire_data: dict, cc_email: str = None) -> dict:
        """Envoie le contrat de bail au locataire (et bailleur en copie)"""
        to_email = locataire_data.get("email")
        bailleur_nom = locataire_data.get("bailleur_nom", "")
        locataire_nom = f"{locataire_data.get('prenom', '')} {locataire_data.get('nom', '')}".strip()
        signature_path = locataire_data.get("signature_path")

        subject = f"Contrat de bail - {locataire_nom}"
        body = f"""Bonjour {locataire_nom},

Veuillez trouver ci-joint votre contrat de bail signé par {bailleur_nom}.

Ce document confirme votre location. Conservez-le précieusement.

Cordialement,
Loyer Bot"""

        pdf_bytes = self.generate_lease_pdf(locataire_data, signature_path=signature_path)
        pdf_filename = f"contrat_bail_{locataire_nom.replace(' ', '_')}.pdf"

        if to_email:
            return self.send_email_with_pdf(to_email, subject, body, pdf_bytes, pdf_filename, cc=cc_email)
        elif cc_email:
            # Pas d'email locataire : envoyer directement au bailleur
            body_bailleur = f"""Bonjour,

Le contrat de bail pour {locataire_nom} a été généré.
Le locataire n'a pas d'adresse email enregistrée.

Cordialement,
Loyer Bot"""
            return self.send_email_with_pdf(cc_email, subject, body_bailleur, pdf_bytes, pdf_filename)
        else:
            logger.warning(f"Aucun email disponible pour envoyer le contrat de {locataire_nom}")
            return {"success": False, "message": "Aucune adresse email disponible"}
