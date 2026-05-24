import requests

print("=" * 60)
print("🧪 Test direct du webhook")
print("=" * 60)

response = requests.post(
    "http://localhost:8001/webhook/whatsapp",
    data={
        "From": "whatsapp:+33784831212",
        "Body": "Bonjour test",
        "MessageSid": "whatsapp:+33784831212",
        "To": "whatsapp:+14155238886",
        "NumMedia": "0"
    }
)

print(f"\n✅ Statut HTTP : {response.status_code}")
print(f"📦 Réponse : {response.json()}")
print("\n" + "=" * 60)
print("Regardez les logs de l'app pour voir si le webhook a été appelé !")
print("=" * 60)