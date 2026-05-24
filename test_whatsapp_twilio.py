"""
Test complet : envoi d'un message via Twilio + réponse automatique de l'Agent IA
Simule exactement ce que Twilio envoie au webhook quand un message WhatsApp arrive
"""

import os
import requests
import time
import sys

# Configuration
SERVER_URL = "http://localhost:8001"
WEBHOOK_URL = f"{SERVER_URL}/webhook/whatsapp"
FROM_NUMBER = "whatsapp:+33784831212"   # Ton numéro (l'expéditeur)
TO_NUMBER = "whatsapp:+14155238886"     # Numéro Twilio sandbox

# Messages de test à envoyer
TEST_MESSAGES = [
    "Bonjour",
    "Montre moi mes locataires",
    "Quels sont les impayés ce mois ?",
    "Donne moi les statistiques",
]


def send_webhook_message(body: str, message_sid: str = None) -> dict:
    """
    Simule un message WhatsApp entrant via Twilio
    Envoie exactement le même format que Twilio envoie au webhook
    """
    if not message_sid:
        message_sid = f"SM{int(time.time())}"

    payload = {
        "From": FROM_NUMBER,
        "To": TO_NUMBER,
        "Body": body,
        "MessageSid": message_sid,
        "NumMedia": "0",
        "AccountSid": os.getenv("TWILIO_ACCOUNT_SID", "ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx"),
        "SmsStatus": "received",
    }

    try:
        response = requests.post(WEBHOOK_URL, data=payload, timeout=60)
        return {
            "status_code": response.status_code,
            "success": response.status_code == 200,
            "raw": response.text
        }
    except requests.exceptions.ConnectionError:
        return {
            "status_code": None,
            "success": False,
            "raw": "ERREUR: Impossible de joindre le serveur. Est-il lancé sur le port 8001 ?"
        }
    except requests.exceptions.Timeout:
        return {
            "status_code": None,
            "success": False,
            "raw": "ERREUR: Timeout - l'agent a mis trop de temps à répondre"
        }


def check_server() -> bool:
    """Vérifie que le serveur est actif"""
    try:
        response = requests.get(f"{SERVER_URL}/health", timeout=5)
        return response.status_code == 200
    except:
        return False


def run_single_test(message: str):
    """Lance un test avec un seul message"""
    print("\n" + "=" * 60)
    print(f"📤 Message envoyé : {message}")
    print("=" * 60)
    print("⏳ Attente de la réponse de l'Agent IA...")

    start = time.time()
    result = send_webhook_message(message)
    elapsed = time.time() - start

    if result["success"]:
        print(f"✅ Statut HTTP : {result['status_code']} ({elapsed:.1f}s)")
        print(f"📦 Réponse serveur : {result['raw']}")
        print("\n💡 La réponse WhatsApp a été envoyée directement sur ton téléphone via Twilio")
    else:
        print(f"❌ Échec (code {result['status_code']}) - {elapsed:.1f}s")
        print(f"   {result['raw']}")

    return result["success"]


def run_all_tests():
    """Lance tous les messages de test"""
    print("=" * 60)
    print("🧪 Test complet Twilio + Agent IA")
    print("=" * 60)

    # Vérifier que le serveur tourne
    print("\n🔍 Vérification du serveur...")
    if not check_server():
        print("❌ Le serveur n'est pas accessible sur http://localhost:8001")
        print("   Lance d'abord : venv\\Scripts\\python -m uvicorn app.main:app --port 8001")
        sys.exit(1)
    print("✅ Serveur actif sur http://localhost:8001")

    # Lancer les tests
    results = []
    for i, message in enumerate(TEST_MESSAGES, 1):
        print(f"\n[Test {i}/{len(TEST_MESSAGES)}]")
        success = run_single_test(message)
        results.append(success)
        if i < len(TEST_MESSAGES):
            print("\n⏸  Pause 2s avant le prochain test...")
            time.sleep(2)

    # Résumé
    print("\n" + "=" * 60)
    print("📊 RÉSUMÉ")
    print("=" * 60)
    nb_ok = sum(results)
    print(f"✅ Réussis  : {nb_ok}/{len(results)}")
    print(f"❌ Échoués : {len(results) - nb_ok}/{len(results)}")
    print("\n📱 Vérifie ton WhatsApp pour voir les réponses de l'agent !")


def run_interactive():
    """Mode interactif : tape un message et reçois la réponse"""
    print("=" * 60)
    print("💬 Mode interactif - Agent IA")
    print("=" * 60)

    if not check_server():
        print("❌ Serveur non accessible sur http://localhost:8001")
        sys.exit(1)

    print("✅ Serveur actif. Tape un message (ou 'quit' pour quitter)\n")

    while True:
        message = input("Toi > ").strip()
        if message.lower() in ("quit", "exit", "q"):
            print("Au revoir !")
            break
        if not message:
            continue

        result = send_webhook_message(message)
        if result["success"]:
            print(f"Bot > Réponse envoyée sur WhatsApp ✅ (vois ton téléphone)")
        else:
            print(f"Bot > ❌ Erreur : {result['raw']}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "interactive":
        run_interactive()
    else:
        run_all_tests()
