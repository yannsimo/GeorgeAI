"""
Email Tools - Actions Email pour l'Agent IA
"""

import os
import logging
from app.services.email_service import EmailService
from typing import Dict, Any

logger = logging.getLogger(__name__)

CONTRACTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "contracts"
)


def _resolve_signature_path(bailleur) -> str | None:
    """
    Retourne le chemin utilisable pour la signature bailleur.
    - Si le fichier existe sur disque → l'utilise directement.
    - Sinon, si bailleur.signature_data est en DB → recrée le fichier dans /tmp/.
    - Sinon → None (pas de signature).
    Compatible Railway (filesystem éphémère).
    """
    if bailleur is None:
        return None
    from app.tools.signature_tools import restore_signature_to_tmp
    path = bailleur.signature_path
    if path and os.path.exists(path):
        return path
    return restore_signature_to_tmp(bailleur)


def _safe_for_fpdf(text: str) -> str:
    """Remplace les caractères non supportés par fpdf2/Helvetica (hors Latin-1)."""
    replacements = {
        "\u2014": "-",   # em dash
        "\u2013": "-",   # en dash
        "\u2018": "'",   # guillemet simple gauche
        "\u2019": "'",   # guillemet simple droit
        "\u201c": '"',   # guillemet double gauche
        "\u201d": '"',   # guillemet double droit
        "\u2026": "...", # ellipsis
        "\u00a0": " ",   # espace insécable
        "\u2022": "-",   # bullet
    }
    for orig, repl in replacements.items():
        text = text.replace(orig, repl)
    return text.encode("latin-1", errors="replace").decode("latin-1")


async def _personalize_template(template_text: str, locataire_data: dict) -> str:
    """
    Utilise Claude pour personnaliser le template du bailleur avec les données du locataire.
    Passe TOUTES les données disponibles (DB + extra_info collectées par l'agent).
    Retourne le texte du contrat personnalisé.
    """
    from anthropic import AsyncAnthropic
    from app.config import settings
    from datetime import date

    client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    # Construire la liste de toutes les données disponibles
    field_labels = {
        "bailleur_nom": "Bailleur",
        "bailleur_email": "Email bailleur",
        "bailleur_telephone": "Téléphone bailleur",
        "prenom": "Prénom locataire",
        "nom": "Nom locataire",
        "telephone": "Téléphone locataire",
        "email": "Email locataire",
        "adresse": "Adresse du bien",
        "appartement": "Appartement/logement",
        "loyer_mensuel": "Loyer mensuel (EUR)",
        "charges": "Charges (EUR)",
        "depot_garantie": "Dépôt de garantie (EUR)",
        "jour_echeance": "Jour d'échéance",
        "surface": "Surface (m²)",
        "duree_bail_mois": "Durée du bail (mois)",
        "date_debut_bail": "Date de début du bail",
        "date_fin_bail": "Date de fin du bail",
        "type_bien": "Type de bien",
        "surface_m2": "Surface (m²)",
        "modalites_paiement": "Modalités de paiement",
        "type_bail": "Type de bail",
        # Garant
        "garant_type": "Type de garant",
        "garant_visale_numero": "Numéro VISALE",
        "garant_visale_date_validite": "Date validité VISALE",
        "garant_nom": "Nom du garant",
        "garant_telephone": "Téléphone du garant",
        "garant_email": "Email du garant",
        "garant_adresse": "Adresse du garant",
        "garant_lien": "Lien garant/locataire",
        "garant_revenus": "Revenus mensuels du garant (EUR)",
        # Données personnelles locataire
        "profession": "Profession du locataire",
        "employeur": "Employeur du locataire",
        "nationalite": "Nationalité du locataire",
        "date_naissance": "Date de naissance du locataire",
    }
    total_mensuel = round(
        float(locataire_data.get("loyer_mensuel", 0)) + float(locataire_data.get("charges", 0)), 2
    )
    data_lines = [f"- Total loyer + charges : {total_mensuel} EUR"]
    for key, label in field_labels.items():
        val = locataire_data.get(key)
        if val is not None and val != "" and key != "signature_path":
            data_lines.append(f"- {label} : {val}")
    data_lines.append(f"- Date du jour : {date.today().strftime('%d/%m/%Y')}")
    data_block = "\n".join(data_lines)

    prompt = (
        "Tu es un assistant juridique. Voici un modèle de contrat de bail fourni par le bailleur :\n\n"
        f"{template_text}\n\n"
        "Personnalise ce contrat avec les données ci-dessous. "
        "Remplace TOUTES les informations génériques, blancs ou placeholders par les vraies données. "
        "Si une donnée est absente, laisse un espace vide lisible (ex: '___________'). "
        "Conserve la structure, les articles et le style du contrat original.\n\n"
        f"{data_block}\n\n"
        "Retourne UNIQUEMENT le contrat personnalisé complet, sans aucun commentaire ni explication."
    )

    response = await client.messages.create(
        model="claude-sonnet-4-5",
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    return response.content[0].text


async def check_template_missing_fields_tool(
    locataire_id: int,
    context: Dict = None,
) -> Dict[str, Any]:
    """
    Analyse le template du bailleur et les données du locataire en DB,
    puis retourne la liste des champs présents dans le template
    qui ne peuvent pas être remplis automatiquement.
    L'agent doit ensuite poser ces questions spécifiques au bailleur.
    """
    import json
    from anthropic import AsyncAnthropic
    from app.database import SessionLocal
    from app.models import Locataire
    from app.config import settings

    bailleur_id = context.get("bailleur_id") if context else None
    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant"}

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        bailleur = locataire.bailleur
        template_text = getattr(bailleur, "contrat_template_text", None) if bailleur else None

        if not template_text:
            return {
                "success": True,
                "has_template": False,
                "missing_fields": [],
                "message": "Aucun template enregistré. Le modèle standard sera utilisé.",
            }

        appart_solo = locataire.appartement_solo

        # Données disponibles en DB (locataire + AppartementSolo si dispo)
        surface = (appart_solo.surface if appart_solo and appart_solo.surface else locataire.surface)
        depot = (appart_solo.depot_garantie if appart_solo and appart_solo.depot_garantie else locataire.depot_garantie)
        duree = (appart_solo.duree_bail_mois if appart_solo and appart_solo.duree_bail_mois else locataire.duree_bail_mois)
        charges = (appart_solo.charges if appart_solo and appart_solo.charges is not None else locataire.charges)
        loyer = (appart_solo.loyer_mensuel if appart_solo and appart_solo.loyer_mensuel else locataire.loyer_mensuel)

        available_data = {
            "Bailleur": bailleur.nom if bailleur else None,
            "Prénom locataire": locataire.prenom,
            "Nom locataire": locataire.nom,
            "Adresse du bien": locataire.adresse,
            "Téléphone locataire": locataire.telephone,
            "Email locataire": locataire.email,
            "Loyer mensuel": f"{loyer} EUR",
            "Charges": f"{charges or 0} EUR",
            "Dépôt de garantie": f"{depot} EUR" if depot else None,
            "Surface": f"{surface} m²" if surface else None,
            "Durée du bail": f"{duree} mois" if duree else None,
            "Date de début": locataire.date_debut_bail.strftime("%d/%m/%Y") if locataire.date_debut_bail else None,
            "Date de fin": locataire.date_fin_bail.strftime("%d/%m/%Y") if locataire.date_fin_bail else None,
            "Jour d'échéance": locataire.jour_echeance,
            # Données AppartementSolo
            "Type de bien": appart_solo.type_bien if appart_solo else None,
            "Type de bail": appart_solo.type_bail if appart_solo else None,
            "Modalités de paiement": appart_solo.modalites_paiement if appart_solo else None,
            # Données personnelles
            "Profession": locataire.profession,
            "Employeur": locataire.employeur,
            "Nationalité": locataire.nationalite,
            "Date de naissance": locataire.date_naissance.strftime("%d/%m/%Y") if locataire.date_naissance else None,
            # Garant
            "Type de garant": locataire.garant.type.value if locataire.garant else None,
            "Nom du garant": (
                f"{locataire.garant.prenom or ''} {locataire.garant.nom or ''}".strip()
                if locataire.garant and locataire.garant.nom else None
            ),
            "Numéro VISALE": locataire.garant.visale_numero if locataire.garant else None,
        }
        available_lines = [f"- {k}: {v}" for k, v in available_data.items() if v is not None]
        available_block = "\n".join(available_lines)

        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        response = await client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=800,
            messages=[{
                "role": "user",
                "content": (
                    "Analyse ce modèle de contrat de bail et les données disponibles.\n\n"
                    f"DONNÉES DISPONIBLES EN BASE:\n{available_block}\n\n"
                    f"TEMPLATE (extrait):\n{template_text[:3000]}\n\n"
                    "Identifie les informations présentes dans le template qui NE SONT PAS dans les données disponibles "
                    "et qui seraient nécessaires pour remplir ce contrat correctement.\n"
                    "Exemples typiques: type de bien (meublé/non meublé), modalités de paiement, "
                    "description du logement, inventaire, clauses spéciales, etc.\n\n"
                    "Retourne UNIQUEMENT un JSON valide, sans texte avant ou après:\n"
                    '{"missing_fields": ['
                    '{"field": "nom_technique", "question": "La question claire à poser au bailleur"}'
                    "]}\n"
                    "Si tout est disponible, retourne: {\"missing_fields\": []}"
                )
            }]
        )

        text = response.content[0].text.strip()
        # Extraire le JSON même si Claude ajoute du texte autour
        import re
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            text = json_match.group(0)
        result = json.loads(text)
        missing = result.get("missing_fields", [])

        return {
            "success": True,
            "has_template": True,
            "missing_fields": missing,
            "count": len(missing),
            "message": (
                f"{len(missing)} champ(s) manquant(s) à collecter avant génération."
                if missing else
                "Toutes les informations nécessaires sont disponibles. Vous pouvez générer directement."
            ),
        }

    except Exception as e:
        logger.error(f"Erreur analyse template: {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()


import re as _re


def _is_section_title(line: str) -> bool:
    """Détecte si une ligne est un titre de section de contrat."""
    s = line.strip()
    if not s or len(s) < 3:
        return False
    # "Article X ..." (insensible à la casse)
    if _re.match(r'^article\s+\d', s, _re.IGNORECASE):
        return True
    # Numérotation romaine ou chiffre en début : "I.", "II.", "1.", "A."
    if _re.match(r'^([IVX]+|[0-9]+|[A-Z])[.\-]\s+\S', s):
        return True
    # Titres tout en majuscules (au moins 2 mots, pas trop long)
    letters = [c for c in s if c.isalpha()]
    if letters and len(s) <= 80 and len(s.split()) >= 2:
        ratio_caps = sum(1 for c in letters if c.isupper()) / len(letters)
        if ratio_caps >= 0.65:
            return True
    return False


def _pdf_header(pdf, bailleur_nom: str, locataire_nom: str, today_str: str):
    """En-tête commune à tous les PDF de contrat."""
    from fpdf import FPDF
    # Bandeau principal
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_fill_color(41, 128, 185)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 16, "CONTRAT DE BAIL D'HABITATION", align="C", fill=True,
             new_x="LMARGIN", new_y="NEXT")

    # Bandeau secondaire gris clair
    pdf.set_font("Helvetica", "", 9)
    pdf.set_fill_color(240, 245, 250)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 7,
             f"  Bailleur : {bailleur_nom}   |   Locataire : {locataire_nom}   |   {today_str}",
             fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)


def _pdf_section_title(pdf, titre: str):
    """Titre de section avec fond bleu clair et texte bleu gras."""
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_fill_color(220, 235, 248)
    pdf.set_text_color(30, 90, 160)
    pdf.set_draw_color(41, 128, 185)
    pdf.set_line_width(0.1)
    pdf.cell(0, 8, f"  {titre}", fill=True, border="LB",
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)


def _pdf_body_text(pdf, text: str):
    """Texte de corps normal justifié."""
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(40, 40, 40)
    pdf.set_x(15)
    pdf.multi_cell(180, 6, text, align="J")
    pdf.ln(1)


def _pdf_signatures(pdf, signature_path: str, today_str: str):
    """Section signatures en bas du contrat."""
    pdf.ln(8)
    pdf.set_draw_color(41, 128, 185)
    pdf.set_line_width(0.4)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.ln(5)

    pdf.set_font("Helvetica", "B", 10)
    pdf.set_text_color(50, 50, 50)
    pdf.cell(0, 7, f"Fait le {today_str}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)

    # Deux colonnes
    pdf.set_font("Helvetica", "B", 10)
    pdf.set_x(15)
    pdf.cell(85, 7, "Signature du Bailleur :")
    pdf.set_x(110)
    pdf.cell(85, 7, "Signature du Locataire :", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)

    # Zone signature bailleur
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

    # Pied de page
    pdf.set_y(-15)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(160, 160, 160)
    pdf.cell(0, 6, "Document genere par Loyer Bot  |  Confidentiel", align="C")


def _generate_pdf_from_template_text(
    personalized_text: str,
    locataire_data: dict,
    signature_path: str = None
) -> bytes:
    """
    Génère un PDF mis en forme depuis le texte personnalisé du template bailleur.
    Détecte intelligemment les titres de sections pour un rendu professionnel.
    """
    from fpdf import FPDF
    from datetime import date as _date

    today_str = _date.today().strftime("%d/%m/%Y")
    bailleur_nom = locataire_data.get("bailleur_nom", "")
    locataire_nom = f"{locataire_data.get('prenom', '')} {locataire_data.get('nom', '')}".strip()

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=22)

    _pdf_header(pdf, bailleur_nom, locataire_nom, today_str)

    # Rendu intelligent paragraphe par paragraphe
    paragraphs = personalized_text.split("\n")
    i = 0
    while i < len(paragraphs):
        raw = paragraphs[i]
        stripped = raw.strip()

        if not stripped:
            pdf.ln(2)
            i += 1
            continue

        safe = _safe_for_fpdf(stripped)

        if _is_section_title(stripped):
            _pdf_section_title(pdf, safe)
        elif stripped.startswith(("-", "•", "*", "·")):
            # Ligne de liste
            pdf.set_font("Helvetica", "", 10)
            pdf.set_text_color(40, 40, 40)
            pdf.set_x(20)
            pdf.multi_cell(175, 6, f"- {safe.lstrip('-•* ·').strip()}", align="L")
            pdf.ln(1)
        else:
            _pdf_body_text(pdf, safe)

        i += 1

    _pdf_signatures(pdf, signature_path, today_str)
    return bytes(pdf.output())


def _generate_docx_from_template_text(
    personalized_text: str,
    locataire_data: dict,
    signature_path: str = None
) -> bytes:
    """
    Génère un DOCX mis en forme depuis le texte personnalisé du template bailleur.
    Détecte intelligemment les titres de sections.
    """
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    from datetime import date as _date
    import io

    today_str = _date.today().strftime("%d/%m/%Y")
    bailleur_nom = locataire_data.get("bailleur_nom", "")
    locataire_nom = f"{locataire_data.get('prenom', '')} {locataire_data.get('nom', '')}".strip()

    doc = Document()

    # Marges
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    # Titre principal
    title = doc.add_heading("CONTRAT DE BAIL D'HABITATION", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if title.runs:
        title.runs[0].font.color.rgb = RGBColor(41, 128, 185)
        title.runs[0].font.size = Pt(18)

    # Sous-titre info
    sub = doc.add_paragraph(
        f"Bailleur : {bailleur_nom}   |   Locataire : {locataire_nom}   |   {today_str}"
    )
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if sub.runs:
        sub.runs[0].font.size = Pt(9)
        sub.runs[0].font.color.rgb = RGBColor(100, 100, 100)
    doc.add_paragraph()

    # Rendu intelligent ligne par ligne
    for line in personalized_text.split("\n"):
        stripped = line.strip()

        if not stripped:
            doc.add_paragraph()
            continue

        if _is_section_title(stripped):
            h = doc.add_heading(stripped, level=1)
            if h.runs:
                h.runs[0].font.color.rgb = RGBColor(30, 90, 160)
                h.runs[0].font.size = Pt(11)
        elif stripped.startswith(("-", "•", "*", "·")):
            p = doc.add_paragraph(stripped.lstrip("-•* ·").strip(), style="List Bullet")
            if p.runs:
                p.runs[0].font.size = Pt(10)
        else:
            p = doc.add_paragraph(stripped)
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if p.runs:
                p.runs[0].font.size = Pt(10)

    # Section signatures
    doc.add_paragraph()
    sig_title = doc.add_heading("SIGNATURES", level=1)
    if sig_title.runs:
        sig_title.runs[0].font.color.rgb = RGBColor(30, 90, 160)

    sig_date = doc.add_paragraph(f"Fait le {today_str}")
    if sig_date.runs:
        sig_date.runs[0].font.bold = True
    doc.add_paragraph()

    table = doc.add_table(rows=3, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text = "Signature du Bailleur :"
    table.cell(0, 1).text = "Signature du Locataire :"
    for col in range(2):
        table.cell(0, col).paragraphs[0].runs[0].font.bold = True
        table.cell(0, col).paragraphs[0].runs[0].font.color.rgb = RGBColor(41, 128, 185)
    table.cell(1, 0).text = ""
    table.cell(1, 1).text = ""
    table.cell(2, 0).text = ""
    table.cell(2, 1).text = ""
    # Hauteur de la zone de signature
    for row in table.rows[1:]:
        for cell in row.cells:
            p = cell.paragraphs[0]
            p.add_run("\n\n\n")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _generate_docx_default(locataire_data: dict, signature_path: str = None) -> bytes:
    """Génère un DOCX professionnel avec le modèle par défaut structuré."""
    from docx import Document
    from docx.shared import Pt, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from datetime import date as _date
    import io

    today_str = _date.today().strftime("%d/%m/%Y")
    bailleur_nom = locataire_data.get("bailleur_nom", "")
    locataire_nom = f"{locataire_data.get('prenom', '')} {locataire_data.get('nom', '')}".strip()

    doc = Document()

    # Marges
    for section in doc.sections:
        section.top_margin = Cm(2)
        section.bottom_margin = Cm(2)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.5)

    # Titre
    title = doc.add_heading("CONTRAT DE BAIL D'HABITATION", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if title.runs:
        title.runs[0].font.color.rgb = RGBColor(41, 128, 185)
        title.runs[0].font.size = Pt(18)

    sub = doc.add_paragraph(
        f"Bailleur : {bailleur_nom}   |   Locataire : {locataire_nom}   |   {today_str}"
    )
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if sub.runs:
        sub.runs[0].font.size = Pt(9)
        sub.runs[0].font.color.rgb = RGBColor(100, 100, 100)
    doc.add_paragraph()

    def section(titre: str):
        h = doc.add_heading(titre, level=1)
        if h.runs:
            h.runs[0].font.color.rgb = RGBColor(30, 90, 160)
            h.runs[0].font.size = Pt(11)

    def ligne(label: str, valeur: str):
        p = doc.add_paragraph()
        r = p.add_run(f"{label} : ")
        r.bold = True
        r.font.color.rgb = RGBColor(41, 128, 185)
        p.add_run(str(valeur)).font.size = Pt(10)

    def corps(texte: str):
        p = doc.add_paragraph(texte)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if p.runs:
            p.runs[0].font.size = Pt(10)

    # Parties
    section("ENTRE LES SOUSSIGNÉS")
    ligne("Bailleur", bailleur_nom)
    doc.add_paragraph()
    ligne("Locataire", locataire_nom)
    if locataire_data.get("telephone"):
        ligne("Téléphone", locataire_data["telephone"])
    if locataire_data.get("email"):
        ligne("Email", locataire_data["email"])

    section("Article 1 - OBJET DU CONTRAT")
    corps("Le Bailleur loue au Locataire, qui accepte, les locaux à usage d'habitation suivants :")
    ligne("Adresse", locataire_data.get("adresse", ""))
    if locataire_data.get("appartement"):
        ligne("Appartement", locataire_data["appartement"])

    section("Article 2 - DURÉE DU BAIL")
    duree = locataire_data.get("duree_bail_mois", 36)
    date_debut = locataire_data.get("date_debut_bail", today_str)
    corps(
        f"Le présent bail est consenti pour une durée de {duree} mois, "
        f"prenant effet à compter du {date_debut}."
    )

    section("Article 3 - LOYER ET CONDITIONS FINANCIÈRES")
    loyer = locataire_data.get("loyer_mensuel", 0)
    charges = locataire_data.get("charges", 0)
    ligne("Loyer mensuel", f"{loyer} EUR")
    ligne("Charges mensuelles", f"{charges} EUR")
    ligne("Total mensuel", f"{round(float(loyer) + float(charges), 2)} EUR")
    ligne("Échéance", f"Le {locataire_data.get('jour_echeance', 5)} de chaque mois")

    section("Article 4 - OBLIGATIONS DU LOCATAIRE")
    for obligation in [
        "Payer le loyer et les charges aux échéances convenues ;",
        "User paisiblement des locaux loués ;",
        "Répondre des dégradations survenues pendant la durée du bail ;",
        "Ne pas transformer les lieux sans accord écrit du Bailleur ;",
        "Souscrire une assurance habitation et en justifier à la demande du Bailleur.",
    ]:
        doc.add_paragraph(obligation, style="List Bullet")

    # Garant (optionnel)
    if locataire_data.get("garant_type"):
        section("GARANT")
        ligne("Type de garant", locataire_data["garant_type"])
        if locataire_data["garant_type"] == "VISALE":
            if locataire_data.get("garant_visale_numero"):
                ligne("Numéro VISALE", locataire_data["garant_visale_numero"])
            if locataire_data.get("garant_visale_date_validite"):
                ligne("Date de validité", locataire_data["garant_visale_date_validite"])
        else:
            if locataire_data.get("garant_nom"):
                ligne("Nom du garant", locataire_data["garant_nom"])
            if locataire_data.get("garant_telephone"):
                ligne("Téléphone", locataire_data["garant_telephone"])
            if locataire_data.get("garant_adresse"):
                ligne("Adresse", locataire_data["garant_adresse"])
            if locataire_data.get("garant_lien"):
                ligne("Lien avec locataire", locataire_data["garant_lien"])
            if locataire_data.get("garant_revenus"):
                ligne("Revenus mensuels", f"{locataire_data['garant_revenus']} EUR")
        doc.add_paragraph()

    section("SIGNATURES")
    sig_date = doc.add_paragraph(f"Fait le {today_str}")
    if sig_date.runs:
        sig_date.runs[0].font.bold = True
    doc.add_paragraph()

    table = doc.add_table(rows=3, cols=2)
    table.style = "Table Grid"
    table.cell(0, 0).text = "Signature du Bailleur :"
    table.cell(0, 1).text = "Signature du Locataire :"
    for col in range(2):
        r = table.cell(0, col).paragraphs[0].runs[0]
        r.font.bold = True
        r.font.color.rgb = RGBColor(41, 128, 185)
    for row in table.rows[1:]:
        for cell in row.cells:
            cell.paragraphs[0].add_run("\n\n\n")

    # Pied de page
    footer_sec = doc.sections[0]
    footer = footer_sec.footer
    fp = footer.paragraphs[0]
    fp.text = "Document généré par Loyer Bot  |  Confidentiel"
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if fp.runs:
        fp.runs[0].font.size = Pt(8)
        fp.runs[0].font.color.rgb = RGBColor(160, 160, 160)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


async def send_email_tool(
        to: str,
        subject: str,
        body: str,
        context: Dict = None
) -> Dict[str, Any]:
    """
    Envoie un email

    Args:
        to: Email du destinataire
        subject: Sujet de l'email
        body: Contenu de l'email
        context: Contexte (non utilisé ici)

    Returns:
        Résultat de l'envoi
    """

    email_service = EmailService()

    try:
        result = email_service.send_email(to, subject, body)
        return {
            "success": result.get("success", False),
            "to": to,
            "subject": subject,
            "message": "Email envoyé" if result.get("success") else "Email non configuré"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }


async def send_receipt_email_tool(
        paiement_id: int,
        to_email: str,
        context: Dict = None
) -> Dict[str, Any]:
    """
    Envoie une quittance de loyer par email

    Args:
        paiement_id: ID du paiement
        to_email: Email du destinataire
        context: Contexte (pour récupérer les données du paiement)

    Returns:
        Résultat de l'envoi
    """

    from app.database import SessionLocal
    from app.models import Paiement

    db = SessionLocal()

    try:
        # Récupérer le paiement
        paiement = db.query(Paiement).filter(
            Paiement.id == paiement_id
        ).first()

        if not paiement:
            return {
                "success": False,
                "error": "Paiement introuvable"
            }

        # Récupérer la signature du bailleur via le locataire
        bailleur = paiement.locataire.bailleur

        # Préparer les données
        paiement_data = {
            "locataire": f"{paiement.locataire.prenom} {paiement.locataire.nom}",
            "montant": paiement.montant_paye,
            "mois": ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                     "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"][paiement.mois - 1],
            "annee": paiement.annee,
            "signature_path": _resolve_signature_path(bailleur),
        }

        # Envoyer la quittance avec le bailleur en copie
        email_service = EmailService()
        cc_email = bailleur.email if bailleur else None
        result = email_service.send_receipt(to_email, paiement_data, cc_email=cc_email)

        return {
            "success": result.get("success", False),
            "paiement_id": paiement_id,
            "to": to_email,
            "cc": cc_email,
            "message": "Quittance envoyée" if result.get("success") else "Email non configuré"
        }

    except Exception as e:
        return {
            "success": False,
            "error": str(e)
        }

    finally:
        db.close()


async def generate_bail_contract_tool(
        locataire_id: int,
        output_format: str = "pdf",
        extra_info: dict = None,
        use_template: bool = True,
        context: Dict = None
) -> Dict[str, Any]:
    """
    Génère le contrat de bail d'un locataire et le sauvegarde sur disque.
    - output_format : "pdf" (défaut) ou "docx" (Word)
    - use_template : True (défaut) → utilise le template bailleur si dispo ; False → modèle standard
    - extra_info : dict optionnel avec les infos collectées par l'agent avant génération
      ex: {"type_bien": "appartement T2", "surface_m2": 45,
           "modalites_paiement": "virement le 5 du mois", "depot_garantie": 900}
    NE l'envoie PAS par email — affiche un aperçu et propose l'envoi.
    """
    from app.database import SessionLocal
    from app.models import Locataire

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        bailleur = locataire.bailleur
        appart_solo = locataire.appartement_solo  # peut être None si ancien locataire
        garant = locataire.garant                 # peut être None

        # Champs DB de base (backward compat)
        locataire_data = {
            "nom": locataire.nom,
            "prenom": locataire.prenom,
            "telephone": locataire.telephone or "",
            "email": locataire.email or "",
            "adresse": locataire.adresse or "",
            "appartement": locataire.appartement or "",
            "loyer_mensuel": locataire.loyer_mensuel,
            "charges": getattr(locataire, "charges", 0) or 0,
            "jour_echeance": locataire.jour_echeance,
            "depot_garantie": locataire.depot_garantie,
            "surface": locataire.surface,
            "duree_bail_mois": locataire.duree_bail_mois or 36,
            "date_debut_bail": locataire.date_debut_bail.strftime("%d/%m/%Y") if locataire.date_debut_bail else "",
            "date_fin_bail": locataire.date_fin_bail.strftime("%d/%m/%Y") if locataire.date_fin_bail else "",
            "bailleur_nom": bailleur.nom if bailleur else "",
            "bailleur_email": bailleur.email if bailleur else "",
            "bailleur_telephone": bailleur.telephone if bailleur else "",
            "signature_path": _resolve_signature_path(bailleur),
            # Données personnelles (nouvelles colonnes)
            "profession": locataire.profession,
            "employeur": locataire.employeur,
            "nationalite": locataire.nationalite,
            "date_naissance": locataire.date_naissance.strftime("%d/%m/%Y") if locataire.date_naissance else None,
            "revenus_mensuels": locataire.revenus_mensuels,
        }

        # Ajouter les infos du garant si présent
        if garant:
            if garant.type.value == "visale":
                locataire_data["garant_type"] = "VISALE"
                locataire_data["garant_visale_numero"] = garant.visale_numero
                locataire_data["garant_visale_date_validite"] = (
                    garant.visale_date_validite.strftime("%d/%m/%Y")
                    if garant.visale_date_validite else None
                )
            else:
                locataire_data["garant_type"] = "Personne physique"
                locataire_data["garant_nom"] = f"{garant.prenom or ''} {garant.nom or ''}".strip()
                locataire_data["garant_telephone"] = garant.telephone
                locataire_data["garant_email"] = garant.email
                locataire_data["garant_adresse"] = garant.adresse
                locataire_data["garant_lien"] = garant.lien_avec_locataire
                locataire_data["garant_revenus"] = garant.revenus_mensuels

        # Enrichir depuis AppartementSolo si disponible (priorité sur les champs directs)
        if appart_solo:
            appart_overrides = {
                "surface": appart_solo.surface,
                "type_bien": appart_solo.type_bien,
                "type_bail": appart_solo.type_bail,
                "modalites_paiement": appart_solo.modalites_paiement,
                "depot_garantie": appart_solo.depot_garantie,
                "duree_bail_mois": appart_solo.duree_bail_mois,
                "charges": appart_solo.charges,
                "loyer_mensuel": appart_solo.loyer_mensuel,
            }
            locataire_data.update({k: v for k, v in appart_overrides.items() if v is not None})

        # Fusionner avec les informations supplémentaires collectées par l'agent
        if extra_info and isinstance(extra_info, dict):
            locataire_data.update({k: v for k, v in extra_info.items() if v is not None})

        nom_complet = f"{locataire.prenom} {locataire.nom}"
        charges = getattr(locataire, "charges", 0) or 0
        signature_ok = "Oui" if locataire_data["signature_path"] else "Non (espace reserve)"
        template_utilise = "Non (modele par defaut)"

        # Normaliser le format demandé
        fmt = (output_format or "pdf").lower().strip()
        if fmt not in ("pdf", "docx"):
            fmt = "pdf"

        # ── Choisir la méthode de génération ──────────────────────────────────
        template_text = (
            getattr(bailleur, "contrat_template_text", None)
            if (bailleur and use_template)
            else None
        )

        if template_text:
            logger.info(f"Template bailleur detecte -> personnalisation pour locataire {locataire_id} (format={fmt})")
            try:
                personalized = await _personalize_template(template_text, locataire_data)
                if fmt == "docx":
                    file_bytes = _generate_docx_from_template_text(
                        personalized, locataire_data,
                        signature_path=locataire_data["signature_path"]
                    )
                else:
                    file_bytes = _generate_pdf_from_template_text(
                        personalized, locataire_data,
                        signature_path=locataire_data["signature_path"]
                    )
                template_utilise = "Oui (template bailleur personnalise)"
            except Exception as e:
                logger.warning(f"Erreur personnalisation template: {e} - fallback modele defaut")
                email_service = EmailService()
                file_bytes = email_service.generate_lease_pdf(
                    locataire_data, signature_path=locataire_data["signature_path"]
                )
                fmt = "pdf"
        else:
            logger.info(f"Pas de template bailleur -> modele defaut pour locataire {locataire_id} (format={fmt})")
            if fmt == "docx":
                file_bytes = _generate_docx_default(
                    locataire_data, signature_path=locataire_data["signature_path"]
                )
            else:
                email_service = EmailService()
                file_bytes = email_service.generate_lease_pdf(
                    locataire_data, signature_path=locataire_data["signature_path"]
                )

        # ── Sauvegarder sur disque ─────────────────────────────────────────────
        os.makedirs(CONTRACTS_DIR, exist_ok=True)
        file_ext = "docx" if fmt == "docx" else "pdf"
        file_path = os.path.join(CONTRACTS_DIR, f"bail_{locataire_id}.{file_ext}")
        with open(file_path, "wb") as f:
            f.write(file_bytes)

        # ── Toujours sauvegarder une version PDF (pour l'envoi par email) ──────
        pdf_path = os.path.join(CONTRACTS_DIR, f"bail_{locataire_id}.pdf")
        if fmt == "docx":
            # Générer aussi le PDF correspondant
            try:
                if template_text and template_utilise != "Non (modele par defaut)":
                    personalized = await _personalize_template(template_text, locataire_data)
                    pdf_bytes_for_email = _generate_pdf_from_template_text(
                        personalized, locataire_data,
                        signature_path=locataire_data["signature_path"]
                    )
                else:
                    _es = EmailService()
                    pdf_bytes_for_email = _es.generate_lease_pdf(
                        locataire_data, signature_path=locataire_data["signature_path"]
                    )
                with open(pdf_path, "wb") as f:
                    f.write(pdf_bytes_for_email)
                logger.info(f"PDF email sauvegardé en parallèle du DOCX: {pdf_path}")
            except Exception as e:
                logger.warning(f"Génération PDF parallèle échouée: {e}")

        # ── Mettre à jour locataire.contrat_path en DB ────────────────────────
        locataire.contrat_path = file_path
        db.commit()

        # ── Envoyer le fichier via WhatsApp au bailleur ───────────────────────
        try:
            from app.config import settings
            from app.services.whatsapp_service import WhatsAppService

            base_url = settings.APP_BASE_URL.rstrip("/")
            bailleur_wa = (bailleur.whatsapp_id or bailleur.telephone) if bailleur else None

            if bailleur_wa and base_url and "localhost" not in base_url:
                public_url = f"{base_url}/files/contracts/{locataire_id}?format={file_ext}"
                ws = WhatsAppService()
                ws.send_message(
                    bailleur_wa,
                    f"📄 Contrat de bail généré pour {nom_complet} (format {file_ext.upper()})",
                    media_url=public_url
                )
                logger.info(f"Contrat envoye via WhatsApp a {bailleur_wa}")
        except Exception as e:
            logger.warning(f"Envoi WhatsApp echoue (non bloquant): {e}")

        format_label = "Word (DOCX)" if fmt == "docx" else "PDF"
        return {
            "success": True,
            "locataire_id": locataire_id,
            "locataire": nom_complet,
            "format": fmt,
            "fichier_sauvegarde": True,
            "template_utilise": template_utilise,
            "locataire_email": locataire.email or "non renseigne",
            "apercu": (
                f"CONTRAT DE BAIL - Apercu ({format_label})\n"
                f"Locataire   : {nom_complet}\n"
                f"Adresse     : {locataire.adresse or 'N/A'}\n"
                f"Loyer       : {locataire.loyer_mensuel} EUR/mois\n"
                f"Charges     : {charges} EUR/mois\n"
                f"Echeance    : le {locataire.jour_echeance} du mois\n"
                f"Bailleur    : {bailleur.nom if bailleur else 'N/A'}\n"
                f"Signature   : {signature_ok}\n"
                f"Template    : {template_utilise}\n"
                f"Email loc.  : {locataire.email or 'non renseigne'}"
            ),
            "message": (
                f"Contrat genere en {format_label} pour {nom_complet}. "
                f"Souhaitez-vous l'envoyer par email"
                f"{' a ' + locataire.email if locataire.email else ' (pas d email enregistre)'}?"
            ),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def send_bail_contract_email_tool(
        locataire_id: int,
        context: Dict = None
) -> Dict[str, Any]:
    """
    Envoie par email le contrat de bail précédemment généré (generate_bail_contract).
    Le locataire est en destinataire, le bailleur en copie.
    """
    from app.database import SessionLocal
    from app.models import Locataire

    # L'email envoie TOUJOURS le PDF (le DOCX reste pour téléchargement WhatsApp)
    pdf_path = os.path.join(CONTRACTS_DIR, f"bail_{locataire_id}.pdf")
    if not os.path.exists(pdf_path):
        return {
            "success": False,
            "error": "Contrat PDF introuvable. Appelez d'abord generate_bail_contract.",
        }
    file_path = pdf_path
    mime_subtype = "pdf"
    file_label = "pdf"

    db = SessionLocal()
    try:
        locataire = db.query(Locataire).filter(Locataire.id == locataire_id).first()
        if not locataire:
            return {"success": False, "error": f"Locataire ID {locataire_id} introuvable"}

        bailleur = locataire.bailleur
        nom_complet = f"{locataire.prenom} {locataire.nom}"

        with open(file_path, "rb") as f:
            file_bytes = f.read()

        file_filename = f"contrat_bail_{nom_complet.replace(' ', '_')}.{file_label}"
        subject = f"Contrat de bail - {nom_complet}"
        body = (
            f"Bonjour {nom_complet},\n\n"
            f"Veuillez trouver ci-joint votre contrat de bail.\n\n"
            f"Cordialement,\nLoyer Bot"
        )

        email_service = EmailService()
        to_email = locataire.email
        cc_email = bailleur.email if bailleur else None

        if to_email:
            result = email_service.send_email_with_file(
                to_email, subject, body, file_bytes, file_filename,
                mime_subtype=mime_subtype, cc=cc_email
            )
        elif cc_email:
            result = email_service.send_email_with_file(
                cc_email, subject, body, file_bytes, file_filename,
                mime_subtype=mime_subtype
            )
        else:
            return {"success": False, "error": "Aucune adresse email disponible"}

        fmt_label = "Word (DOCX)" if file_label == "docx" else "PDF"
        return {
            "success": result.get("success", False),
            "locataire": nom_complet,
            "format": fmt_label,
            "to": to_email or "(pas d'email)",
            "cc": cc_email,
            "message": (
                f"Contrat {fmt_label} envoye par email a {to_email}"
                if result.get("success")
                else result.get("message", "Erreur envoi")
            ),
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()