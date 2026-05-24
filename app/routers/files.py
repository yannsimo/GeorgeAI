"""
Route de téléchargement des fichiers générés (contrats PDF, etc.)
Nécessite APP_BASE_URL dans .env pointant vers l'URL publique (ex: ngrok)
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
import os

router = APIRouter(prefix="/files", tags=["files"])

CONTRACTS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "contracts"
)


@router.get("/contracts/{locataire_id}")
async def serve_contract(locataire_id: int, format: str = "pdf"):
    """Sert le contrat de bail d'un locataire en PDF ou DOCX (pour envoi WhatsApp via Twilio)"""
    fmt = format.lower().strip()
    if fmt == "docx":
        file_path = os.path.join(CONTRACTS_DIR, f"bail_{locataire_id}.docx")
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = f"contrat_bail_{locataire_id}.docx"
    else:
        file_path = os.path.join(CONTRACTS_DIR, f"bail_{locataire_id}.pdf")
        media_type = "application/pdf"
        filename = f"contrat_bail_{locataire_id}.pdf"

    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Contrat introuvable")

    return FileResponse(file_path, media_type=media_type, filename=filename)
