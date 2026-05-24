"""
Tests de déploiement — vérifie que tous les services sont opérationnels.
Usage : python test_deployment.py
"""

import os
import sys
import httpx
import asyncio
from dotenv import load_dotenv

load_dotenv()

APP_URL = os.getenv("APP_URL", "https://web-production-c182.up.railway.app")

PASS = "[OK]"
FAIL = "[FAIL]"
WARN = "[WARN]"


def test_health():
    """Test 1 — L'app Railway répond"""
    print("\n[1] Health check de l'app...")
    try:
        r = httpx.get(f"{APP_URL}/health", timeout=10)
        if r.status_code == 200 and r.json().get("status") == "healthy":
            print(f"  {PASS} App en ligne — version {r.json().get('version')}")
            return True
        else:
            print(f"  {FAIL} Réponse inattendue : {r.status_code} {r.text}")
            return False
    except Exception as e:
        print(f"  {FAIL} Impossible de joindre l'app : {e}")
        return False


def test_database():
    """Test 2 — Connexion à la base de données"""
    print("\n[2] Connexion base de données...")
    try:
        from app.database import SessionLocal
        from app.models import Bailleur
        db = SessionLocal()
        count = db.query(Bailleur).count()
        db.close()
        print(f"  {PASS} DB connectée — {count} bailleur(s) en base")
        return True
    except Exception as e:
        print(f"  {FAIL} Erreur DB : {e}")
        return False


async def test_anthropic():
    """Test 3 — Clé Anthropic et crédits"""
    print("\n[3] API Anthropic (Claude)...")
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        print(f"  {FAIL} ANTHROPIC_API_KEY non définie")
        return False
    try:
        from anthropic import AsyncAnthropic
        client = AsyncAnthropic(api_key=api_key)
        response = await client.messages.create(
            model="claude-haiku-4-5",
            max_tokens=20,
            messages=[{"role": "user", "content": "Réponds juste : OK"}]
        )
        reply = response.content[0].text.strip()
        print(f"  {PASS} Anthropic répond : \"{reply}\"")
        return True
    except Exception as e:
        err = str(e)
        if "credit balance" in err.lower():
            print(f"  {FAIL} Crédits Anthropic épuisés — recharge sur console.anthropic.com")
        elif "invalid" in err.lower() and "key" in err.lower():
            print(f"  {FAIL} Clé Anthropic invalide")
        else:
            print(f"  {FAIL} Erreur Anthropic : {e}")
        return False


def test_twilio():
    """Test 4 — Credentials Twilio"""
    print("\n[4] Credentials Twilio...")
    sid = os.getenv("TWILIO_ACCOUNT_SID", "").strip()
    token = os.getenv("TWILIO_AUTH_TOKEN", "").strip()
    if not sid or not token:
        print(f"  {FAIL} TWILIO_ACCOUNT_SID ou TWILIO_AUTH_TOKEN manquants")
        return False
    try:
        from twilio.rest import Client
        client = Client(sid, token)
        account = client.api.accounts(sid).fetch()
        print(f"  {PASS} Twilio OK — compte : {account.friendly_name}")
        return True
    except Exception as e:
        print(f"  {FAIL} Erreur Twilio : {e}")
        return False


async def main():
    print("=" * 50)
    print("Tests de déploiement — George Bot")
    print("=" * 50)

    results = []
    results.append(test_health())
    results.append(test_database())
    results.append(await test_anthropic())
    results.append(test_twilio())

    passed = sum(results)
    total = len(results)

    print("\n" + "=" * 50)
    print(f"Résultat : {passed}/{total} tests réussis")
    if passed == total:
        print(f"{PASS} Tout est opérationnel !")
    else:
        print(f"{WARN} {total - passed} test(s) en échec — voir détails ci-dessus")
    print("=" * 50)

    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    asyncio.run(main())
