"""
Contract Template Tools - Enregistrement et gestion du modèle de contrat de bail du bailleur
"""

import os
import io
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

TEMPLATES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "templates"
)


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
    # Dernier passage : tout ce qui n'est pas Latin-1 → '?'
    return text.encode("latin-1", errors="replace").decode("latin-1")


async def _extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extrait le texte d'un PDF avec PyPDF2."""
    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(pdf_bytes))
        pages_text = []
        for page in reader.pages:
            t = page.extract_text()
            if t:
                pages_text.append(t)
        return "\n".join(pages_text)
    except Exception as e:
        logger.error(f"Erreur extraction PDF: {e}")
        return ""


def _extract_text_from_docx(docx_bytes: bytes) -> str:
    """Extrait le texte d'un document Word (.docx) avec python-docx."""
    try:
        from docx import Document
        doc = Document(io.BytesIO(docx_bytes))
        lines = []
        for para in doc.paragraphs:
            if para.text.strip():
                lines.append(para.text)
        # Inclure aussi les tableaux
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    lines.append(row_text)
        return "\n".join(lines)
    except Exception as e:
        logger.error(f"Erreur extraction DOCX: {e}")
        return ""


async def _extract_text_from_image(image_bytes: bytes, content_type: str) -> str:
    """Extrait le texte d'une image via Claude vision."""
    import base64
    from anthropic import AsyncAnthropic
    from app.config import settings

    media_type_map = {
        "image/jpeg": "image/jpeg",
        "image/png": "image/png",
        "image/webp": "image/webp",
        "image/gif": "image/gif",
    }
    mt = media_type_map.get(content_type, "image/jpeg")

    try:
        client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        b64 = base64.standard_b64encode(image_bytes).decode()

        response = await client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=4000,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {"type": "base64", "media_type": mt, "data": b64}
                    },
                    {
                        "type": "text",
                        "text": (
                            "Extrais TOUT le texte de ce document (contrat de bail) "
                            "mot pour mot, en conservant la structure (titres, articles, alinéas). "
                            "Retourne uniquement le texte brut, sans commentaires."
                        )
                    }
                ]
            }]
        )
        return response.content[0].text
    except Exception as e:
        logger.error(f"Erreur extraction image via Claude: {e}")
        return ""


async def save_contract_template_tool(
    context: Dict = None,
    media_url: str = None,
    text: str = None,
) -> Dict[str, Any]:
    """
    Enregistre le modèle de contrat de bail du bailleur.

    Accepte :
    - media_url : URL Twilio d'un PDF ou d'une image du contrat
    - text      : texte brut du contrat envoyé directement en message

    Extrait le texte, le sauvegarde dans Bailleur.contrat_template_text.
    """
    from app.database import SessionLocal
    from app.models import Bailleur
    from app.config import settings

    bailleur_id = context.get("bailleur_id") if context else None
    media_content_type = (context.get("media_content_type") or "") if context else ""

    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant dans le contexte"}

    extracted_text = None
    template_path = None

    # ── CAS 1 : texte direct ──────────────────────────────────────────────────
    if text and not media_url:
        extracted_text = text
        logger.info(f"Template texte direct reçu ({len(text)} caractères)")

    # ── CAS 2 : fichier (PDF ou image) ───────────────────────────────────────
    elif media_url:
        import httpx

        logger.info(f"Téléchargement template depuis : {media_url}")
        try:
            async with httpx.AsyncClient() as client:
                r = await client.get(
                    media_url,
                    auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
                    follow_redirects=True,
                    timeout=30.0,
                )
            file_bytes = r.content
            content_type = r.headers.get("content-type", media_content_type).split(";")[0].strip()
        except Exception as e:
            return {"success": False, "error": f"Téléchargement échoué: {e}"}

        # Sauvegarder le fichier original
        ext_map = {
            "application/pdf": ".pdf",
            "image/jpeg": ".jpg",
            "image/png": ".png",
            "image/webp": ".webp",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
            "application/msword": ".docx",
            "application/octet-stream": ".docx",  # Twilio renvoie parfois ce type générique pour les DOCX
        }
        ext = ext_map.get(content_type, ".bin")
        os.makedirs(TEMPLATES_DIR, exist_ok=True)
        template_path = os.path.join(TEMPLATES_DIR, f"template_bailleur_{bailleur_id}{ext}")
        with open(template_path, "wb") as f:
            f.write(file_bytes)
        logger.info(f"Fichier template sauvegardé : {template_path}")

        # Extraction du texte selon le type
        is_docx = (
            "wordprocessingml" in content_type
            or "msword" in content_type
            or (content_type == "application/octet-stream" and (media_url or "").endswith(".docx"))
            or ext == ".docx"
        )
        if "pdf" in content_type:
            logger.info("Extraction texte depuis PDF (PyPDF2)...")
            extracted_text = await _extract_text_from_pdf(file_bytes)
        elif is_docx:
            logger.info("Extraction texte depuis Word DOCX (python-docx)...")
            extracted_text = _extract_text_from_docx(file_bytes)
        elif "image" in content_type:
            logger.info("Extraction texte depuis image (Claude vision)...")
            extracted_text = await _extract_text_from_image(file_bytes, content_type)
        else:
            return {
                "success": False,
                "error": f"Format non supporté: {content_type}. Envoyez un PDF, un fichier Word (.docx) ou une image."
            }

    else:
        return {
            "success": False,
            "error": "Fournissez soit un fichier (media_url) soit du texte."
        }

    if not extracted_text or not extracted_text.strip():
        return {
            "success": False,
            "error": (
                "Impossible d'extraire le texte du template. "
                "Vérifiez que le fichier contient du texte lisible (pas un scan image dans un PDF, etc.)."
            )
        }

    # ── Sauvegarder en DB ────────────────────────────────────────────────────
    db = SessionLocal()
    try:
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()
        if not bailleur:
            return {"success": False, "error": f"Bailleur ID {bailleur_id} introuvable"}

        bailleur.contrat_template_text = extracted_text
        if template_path:
            bailleur.contrat_template_path = template_path
        db.commit()

        preview = extracted_text[:300].strip() + ("..." if len(extracted_text) > 300 else "")
        logger.info(f"Template enregistré pour bailleur {bailleur_id} ({len(extracted_text)} chars)")

        return {
            "success": True,
            "message": (
                f"Votre modèle de contrat de bail a été enregistré ({len(extracted_text)} caractères). "
                f"Il sera utilisé automatiquement lors de la prochaine génération de contrat."
            ),
            "apercu": preview,
        }

    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()


async def delete_contract_template_tool(
    context: Dict = None,
) -> Dict[str, Any]:
    """Supprime le template de contrat de bail du bailleur (retour au modèle par défaut)."""
    from app.database import SessionLocal
    from app.models import Bailleur

    bailleur_id = context.get("bailleur_id") if context else None
    if not bailleur_id:
        return {"success": False, "error": "bailleur_id manquant"}

    db = SessionLocal()
    try:
        bailleur = db.query(Bailleur).filter(Bailleur.id == bailleur_id).first()
        if not bailleur:
            return {"success": False, "error": f"Bailleur ID {bailleur_id} introuvable"}

        bailleur.contrat_template_text = None
        bailleur.contrat_template_path = None
        db.commit()

        return {
            "success": True,
            "message": "Template supprimé. Le modèle par défaut sera utilisé à la prochaine génération."
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        db.close()
