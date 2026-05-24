"""
Excel Tools - Génération d'un fichier Excel de synthèse pour le bailleur
"""

import io
import logging
from datetime import date, datetime
from typing import Dict, Any

logger = logging.getLogger(__name__)

# ── Styles openpyxl ──────────────────────────────────────────────────────────

def _header_style():
    from openpyxl.styles import Font, PatternFill, Alignment
    font = Font(bold=True, color="FFFFFF", size=11)
    fill = PatternFill("solid", fgColor="2980B9")
    align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    return font, fill, align


def _title_style():
    from openpyxl.styles import Font, PatternFill, Alignment
    font = Font(bold=True, color="FFFFFF", size=13)
    fill = PatternFill("solid", fgColor="1A5276")
    align = Alignment(horizontal="left", vertical="center")
    return font, fill, align


def _section_style():
    from openpyxl.styles import Font, PatternFill, Alignment
    font = Font(bold=True, color="FFFFFF", size=11)
    fill = PatternFill("solid", fgColor="5DADE2")
    align = Alignment(horizontal="left", vertical="center")
    return font, fill, align


def _alt_fill(row_index: int):
    from openpyxl.styles import PatternFill
    if row_index % 2 == 0:
        return PatternFill("solid", fgColor="EAF4FB")
    return None


def _money_fmt():
    return '#,##0.00 "EUR"'


def _pct_fmt():
    return '0.00"%"'


def _apply_header_row(ws, row: int, values: list):
    font, fill, align = _header_style()
    for col, val in enumerate(values, start=1):
        cell = ws.cell(row=row, column=col, value=val)
        cell.font = font
        cell.fill = fill
        cell.alignment = align


def _autofit(ws, min_width=10, max_width=40):
    for col in ws.columns:
        max_len = 0
        col_letter = col[0].column_letter
        for cell in col:
            try:
                if cell.value:
                    max_len = max(max_len, len(str(cell.value)))
            except Exception:
                pass
        ws.column_dimensions[col_letter].width = min(max(max_len + 2, min_width), max_width)


# ── Feuille 1 : Tableau de bord ──────────────────────────────────────────────

def _sheet_dashboard(wb, bailleur, locataires, paiements):
    from openpyxl.styles import Font, PatternFill, Alignment

    ws = wb.active
    ws.title = "Tableau de bord"
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 20

    title_font, title_fill, title_align = _title_style()
    section_font, section_fill, section_align = _section_style()

    def write_title(row, text):
        cell = ws.cell(row=row, column=1, value=text)
        cell.font = title_font
        cell.fill = title_fill
        cell.alignment = title_align
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)

    def write_section(row, text):
        cell = ws.cell(row=row, column=1, value=text)
        cell.font = section_font
        cell.fill = section_fill
        ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=2)

    def write_kv(row, label, value, number_fmt=None):
        ws.cell(row=row, column=1, value=label).font = Font(bold=True)
        cell = ws.cell(row=row, column=2, value=value)
        if number_fmt:
            cell.number_format = number_fmt

    # Titre principal
    write_title(1, f"BILAN GESTION LOCATIVE — {bailleur.nom.upper()}")
    ws.cell(row=2, column=1, value=f"Généré le {date.today().strftime('%d/%m/%Y')}").font = Font(italic=True, color="888888")

    # ── Synthèse générale ──
    write_section(4, "SYNTHÈSE GÉNÉRALE")
    actifs = [l for l in locataires if l.actif]
    inactifs = [l for l in locataires if not l.actif]
    loyer_total = sum(l.loyer_mensuel for l in actifs)
    charges_total = sum(getattr(l, "charges", 0) or 0 for l in actifs)

    write_kv(5, "Locataires actifs", len(actifs))
    write_kv(6, "Locataires archivés", len(inactifs))
    write_kv(7, "Loyer mensuel total (actifs)", loyer_total, _money_fmt())
    write_kv(8, "Charges mensuelles total (actifs)", charges_total, _money_fmt())
    write_kv(9, "Total mensuel (loyer + charges)", loyer_total + charges_total, _money_fmt())

    # ── Mois en cours ──
    now = datetime.now()
    mois_noms = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                 "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
    mois_label = f"{mois_noms[now.month - 1]} {now.year}"

    p_mois = [p for p in paiements if p.mois == now.month and p.annee == now.year]
    attendu_m = sum(p.montant_du for p in p_mois)
    recu_m = sum(p.montant_paye for p in p_mois)
    impaye_m = attendu_m - recu_m
    taux_m = (recu_m / attendu_m * 100) if attendu_m > 0 else 0

    write_section(11, f"MOIS EN COURS — {mois_label.upper()}")
    write_kv(12, "Attendu", attendu_m, _money_fmt())
    write_kv(13, "Reçu", recu_m, _money_fmt())
    write_kv(14, "Impayé", impaye_m, _money_fmt())
    write_kv(15, "Taux de recouvrement", taux_m / 100, _pct_fmt())

    # ── Bilan annuel ──
    write_section(17, f"BILAN ANNUEL {now.year}")
    _apply_header_row(ws, 18, ["Mois", "Attendu (EUR)", "Reçu (EUR)", "Impayé (EUR)", "Taux (%)"])
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 18
    ws.column_dimensions["E"].width = 18

    p_annee = [p for p in paiements if p.annee == now.year]
    for i, m in enumerate(range(1, 13), start=19):
        p_m = [p for p in p_annee if p.mois == m]
        att = sum(p.montant_du for p in p_m)
        rec = sum(p.montant_paye for p in p_m)
        imp = att - rec
        taux = (rec / att * 100) if att > 0 else 0
        fill = _alt_fill(i)
        for col, val, fmt in [
            (1, mois_noms[m - 1], None),
            (2, att, _money_fmt()),
            (3, rec, _money_fmt()),
            (4, imp, _money_fmt()),
            (5, round(taux, 2), _pct_fmt()),
        ]:
            cell = ws.cell(row=i, column=col, value=val)
            if fmt:
                cell.number_format = fmt
            if fill:
                cell.fill = fill


# ── Feuille 2 : Locataires ───────────────────────────────────────────────────

def _sheet_locataires(wb, locataires):
    ws = wb.create_sheet("Locataires")

    headers = [
        "Prénom", "Nom", "Téléphone", "Email",
        "Adresse", "Appartement", "Surface (m²)",
        "Loyer (EUR)", "Charges (EUR)", "Total mensuel (EUR)",
        "Dépôt garantie (EUR)", "Jour échéance", "Date début bail", "Statut"
    ]
    _apply_header_row(ws, 1, headers)

    for i, loc in enumerate(locataires, start=2):
        loyer = loc.loyer_mensuel or 0
        charges = getattr(loc, "charges", 0) or 0
        depot = getattr(loc, "depot_garantie", None)
        surface = getattr(loc, "surface", None)
        fill = _alt_fill(i)

        row_data = [
            loc.prenom or "",
            loc.nom or "",
            loc.telephone or "",
            loc.email or "",
            loc.adresse or "",
            loc.appartement or "",
            surface,
            loyer,
            charges,
            loyer + charges,
            depot,
            loc.jour_echeance,
            loc.date_debut_bail.strftime("%d/%m/%Y") if loc.date_debut_bail else "",
            "Actif" if loc.actif else "Archivé",
        ]
        for col, val in enumerate(row_data, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            if col in (8, 9, 10, 11) and val is not None:
                cell.number_format = _money_fmt()
            if fill:
                cell.fill = fill

    _autofit(ws)


# ── Feuille 3 : Paiements ────────────────────────────────────────────────────

def _sheet_paiements(wb, paiements):
    ws = wb.create_sheet("Paiements")
    mois_noms = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                 "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]

    headers = [
        "Locataire", "Appartement", "Mois", "Année",
        "Montant dû (EUR)", "Montant payé (EUR)", "Écart (EUR)",
        "Statut", "Date paiement"
    ]
    _apply_header_row(ws, 1, headers)

    statut_labels = {
        "PAYE": "✅ Payé",
        "IMPAYE": "❌ Impayé",
        "PARTIEL": "⚠️ Partiel",
        "EN_ATTENTE": "⏳ En attente",
    }

    for i, p in enumerate(paiements, start=2):
        du = p.montant_du or 0
        paye = p.montant_paye or 0
        ecart = du - paye
        fill = _alt_fill(i)

        row_data = [
            f"{p.locataire.prenom} {p.locataire.nom}",
            p.locataire.appartement or "",
            mois_noms[p.mois - 1],
            p.annee,
            du,
            paye,
            ecart,
            statut_labels.get(p.statut.value, p.statut.value),
            p.date_paiement.strftime("%d/%m/%Y") if p.date_paiement else "",
        ]
        for col, val in enumerate(row_data, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            if col in (5, 6, 7) and isinstance(val, (int, float)):
                cell.number_format = _money_fmt()
            if fill:
                cell.fill = fill

    _autofit(ws)


# ── Feuille 4 : Bilan par locataire ─────────────────────────────────────────

def _sheet_bilan_locataires(wb, locataires, paiements):
    ws = wb.create_sheet("Bilan par locataire")
    mois_noms = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
                 "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
    now = datetime.now()

    headers = [
        "Locataire", "Appartement", "Loyer",
        "Nb mois payés", "Nb mois impayés", "Nb mois partiels",
        "Total attendu", "Total reçu", "Total impayé", "Taux recouvrement (%)"
    ]
    _apply_header_row(ws, 1, headers)

    for i, loc in enumerate(locataires, start=2):
        p_loc = [p for p in paiements if p.locataire_id == loc.id]
        payes = sum(1 for p in p_loc if p.statut.value == "PAYE")
        impayes = sum(1 for p in p_loc if p.statut.value == "IMPAYE")
        partiels = sum(1 for p in p_loc if p.statut.value == "PARTIEL")
        att = sum(p.montant_du for p in p_loc)
        rec = sum(p.montant_paye for p in p_loc)
        imp = att - rec
        taux = round(rec / att * 100, 2) if att > 0 else 0
        fill = _alt_fill(i)

        row_data = [
            f"{loc.prenom} {loc.nom}",
            loc.appartement or "",
            loc.loyer_mensuel,
            payes, impayes, partiels,
            att, rec, imp, taux,
        ]
        for col, val in enumerate(row_data, start=1):
            cell = ws.cell(row=i, column=col, value=val)
            if col in (3, 7, 8, 9):
                cell.number_format = _money_fmt()
            if col == 10:
                cell.number_format = _pct_fmt()
            if fill:
                cell.fill = fill

    _autofit(ws)


# ── Construction du workbook ─────────────────────────────────────────────────

def build_excel(bailleur, locataires, paiements) -> bytes:
    from openpyxl import Workbook

    wb = Workbook()
    _sheet_dashboard(wb, bailleur, locataires, paiements)
    _sheet_locataires(wb, locataires)
    _sheet_paiements(wb, paiements)
    _sheet_bilan_locataires(wb, locataires, paiements)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


# ── Tool IA ──────────────────────────────────────────────────────────────────

async def generate_excel_tool(context: Dict = None) -> Dict[str, Any]:
    """
    Génère un fichier Excel de synthèse (locataires, paiements, stats)
    et l'envoie par email au bailleur.
    """
    from app.database import SessionLocal
    from app.models import Bailleur, Locataire, Paiement
    from app.services.email_service import EmailService

    bailleur_id = context.get("bailleur_id") if context else None
    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant dans le contexte"}

    db = SessionLocal()
    try:
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()
        if not bailleur:
            return {"success": False, "error": "Bailleur introuvable"}

        if not bailleur.email:
            return {
                "success": False,
                "error": "Aucune adresse email configurée pour ce bailleur. Impossible d'envoyer l'Excel.",
            }

        locataires = (
            db.query(Locataire)
            .filter(Locataire.bailleur_id == bailleur_id)
            .order_by(Locataire.actif.desc(), Locataire.nom)
            .all()
        )
        paiements = (
            db.query(Paiement)
            .join(Locataire)
            .filter(Locataire.bailleur_id == bailleur_id)
            .order_by(Paiement.annee.desc(), Paiement.mois.desc())
            .all()
        )

        logger.info(f"Génération Excel bailleur {bailleur_id} : {len(locataires)} locataires, {len(paiements)} paiements")
        excel_bytes = build_excel(bailleur, locataires, paiements)

        filename = f"bilan_{bailleur.nom.replace(' ', '_')}_{date.today().strftime('%Y%m%d')}.xlsx"
        email_service = EmailService()
        result = email_service.send_excel(bailleur.email, excel_bytes, filename, bailleur.nom)

        if result.get("success"):
            return {
                "success": True,
                "sent_to": bailleur.email,
                "filename": filename,
                "nb_locataires": len(locataires),
                "nb_paiements": len(paiements),
                "message": f"Excel envoyé à {bailleur.email}",
            }
        else:
            return {"success": False, "error": result.get("message", "Erreur d'envoi email")}

    except Exception as e:
        logger.error(f"Erreur génération Excel : {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()
