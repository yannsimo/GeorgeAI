"""
Service Bridge API - Connexion bancaire Open Banking (PSD2)
Documentation : https://docs.bridgeapi.io/
"""

import httpx
import hmac
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from app.config import settings

logger = logging.getLogger(__name__)


class BridgeService:
    """
    Service d'intégration avec Bridge API (Open Banking).
    Gère l'authentification, la connexion des comptes et la récupération des transactions.
    """

    def __init__(self):
        self.base_url = "https://api.bridgeapi.io/v3/aggregation"
        self.client_id = settings.BRIDGE_CLIENT_ID
        self.client_secret = settings.BRIDGE_CLIENT_SECRET
        self.webhook_secret = settings.BRIDGE_WEBHOOK_SECRET

    def is_configured(self) -> bool:
        """Vérifie si Bridge API est configuré"""
        return bool(self.client_id and self.client_secret)

    def _get_headers(self, access_token: Optional[str] = None) -> Dict[str, str]:
        """Construit les headers communs à toutes les requêtes Bridge"""
        headers = {
            "Bridge-Version": "2025-01-15",
            "Content-Type": "application/json",
            "Client-Id": self.client_id,
            "Client-Secret": self.client_secret,
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    async def create_user(self, external_user_id: str) -> Dict[str, Any]:
        """
        Crée un utilisateur Bridge pour un bailleur.
        external_user_id : identifiant unique côté notre app (ex: "bailleur_42")
        Retourne : { "uuid": "...", "external_user_id": "..." }
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/users",
                headers=self._get_headers(),
                json={"external_user_id": external_user_id},
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            logger.info(f"Utilisateur Bridge créé : {data.get('uuid')}")
            return data

    async def authenticate_user(self, bridge_user_uuid: str) -> Dict[str, Any]:
        """
        Authentifie un utilisateur Bridge et obtient un access_token.
        Retourne : { "access_token": "...", "expires_at": "..." }
        """
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/authorization/token",
                headers=self._get_headers(),
                json={"user_uuid": bridge_user_uuid},
                timeout=30.0
            )
            response.raise_for_status()
            return response.json()

    async def get_connect_url(
        self,
        access_token: str,
        redirect_url: str,
        prefill_email: Optional[str] = None
    ) -> str:
        """
        Génère l'URL de connexion bancaire Bridge Connect.
        Le bailleur ouvre ce lien pour connecter sa banque.
        Retourne l'URL de redirection Bridge.
        """
        payload = {}
        if prefill_email:
            payload["user_email"] = prefill_email

        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.base_url}/connect-sessions",
                headers=self._get_headers(access_token),
                json=payload,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            return data.get("url", "")

    async def get_transactions(
        self,
        access_token: str,
        account_id: Optional[int] = None,
        since: Optional[datetime] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Récupère les transactions bancaires récentes.

        Chaque transaction retournée ressemble à :
        {
            "id": 12345,
            "label": "VIREMENT MARTIN SOPHIE",
            "amount": 750.0,        # positif = crédit (argent reçu)
            "date": "2024-02-05",
            "account_id": 67890,
            "currency_code": "EUR",
            "description": "Loyer février"
        }
        """
        params = {"limit": limit}
        if account_id:
            params["account_id"] = account_id
        if since:
            params["since"] = since.strftime("%Y-%m-%d")

        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/transactions/updated",
                headers=self._get_headers(access_token),
                params=params,
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            return data.get("resources", [])

    async def get_accounts(self, access_token: str) -> List[Dict[str, Any]]:
        """
        Liste les comptes bancaires connectés de l'utilisateur.
        Permet d'identifier le compte IBAN du bailleur.
        """
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.base_url}/accounts",
                headers=self._get_headers(access_token),
                timeout=30.0
            )
            response.raise_for_status()
            data = response.json()
            return data.get("resources", [])

    def verify_webhook_signature(
        self,
        payload_bytes: bytes,
        signature_header: str
    ) -> bool:
        """
        Vérifie la signature HMAC-SHA256 du webhook Bridge.
        Header Bridge : X-Bridge-Signature: sha256=xxx
        """
        if not self.webhook_secret:
            logger.warning("BRIDGE_WEBHOOK_SECRET non configuré — signature non vérifiée")
            return True  # En dev, on accepte sans vérif

        expected = hmac.new(
            self.webhook_secret.encode(),
            payload_bytes,
            hashlib.sha256
        ).hexdigest()

        received = signature_header.replace("sha256=", "")
        return hmac.compare_digest(expected, received)

    async def refresh_token_if_needed(
        self,
        bridge_user_uuid: str,
        token_expires_at: Optional[datetime]
    ) -> Optional[str]:
        """
        Rafraîchit le token s'il expire dans moins de 5 minutes.
        Retourne le nouveau access_token ou None si encore valide.
        """
        if token_expires_at and datetime.utcnow() < token_expires_at - timedelta(minutes=5):
            return None  # Token encore valide

        data = await self.authenticate_user(bridge_user_uuid)
        return data.get("access_token")
