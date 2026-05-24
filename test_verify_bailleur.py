"""
Vérifie qu'un bailleur a bien été créé et que le message de bienvenue a été envoyé
"""

from dotenv import load_dotenv
load_dotenv()

from app.database import SessionLocal
from app.models import Bailleur, Message
from datetime import datetime, timedelta


def check_bailleurs():
    db = SessionLocal()
    try:
        print("=" * 60)
        print("👥 BAILLEURS ENREGISTRÉS EN BASE")
        print("=" * 60)

        bailleurs = db.query(Bailleur).all()

        if not bailleurs:
            print("❌ Aucun bailleur en base de données")
            return

        for b in bailleurs:
            print(f"\n🏠 Bailleur ID {b.id}")
            print(f"   Nom       : {b.nom}")
            print(f"   Téléphone : {b.telephone}")
            print(f"   Email     : {b.email}")
            print(f"   WhatsApp  : {b.whatsapp_id}")
            print(f"   Superuser : {'✅ Oui' if b.is_superuser else '❌ Non'}")
            print(f"   Créé le   : {b.created_at.strftime('%d/%m/%Y %H:%M') if b.created_at else 'N/A'}")

    finally:
        db.close()


def check_messages_recents():
    db = SessionLocal()
    try:
        print("\n" + "=" * 60)
        print("📨 MESSAGES WHATSAPP (dernières 24h)")
        print("=" * 60)

        depuis = datetime.utcnow() - timedelta(hours=24)
        messages = db.query(Message).filter(
            Message.created_at >= depuis
        ).order_by(Message.created_at.desc()).all()

        if not messages:
            print("❌ Aucun message dans les dernières 24h")
            return

        for m in messages:
            direction = "📤 ENVOYÉ" if m.direction == "OUT" else "📥 REÇU"
            print(f"\n{direction} — {m.created_at.strftime('%H:%M:%S')}")
            print(f"   Numéro  : {m.whatsapp_id}")
            print(f"   Message : {m.contenu[:100]}{'...' if len(m.contenu) > 100 else ''}")

    finally:
        db.close()


def check_message_bienvenue(telephone: str):
    db = SessionLocal()
    try:
        print("\n" + "=" * 60)
        print(f"🔍 VÉRIFICATION MESSAGE DE BIENVENUE pour {telephone}")
        print("=" * 60)

        # Chercher le bailleur
        bailleur = db.query(Bailleur).filter(
            Bailleur.telephone == telephone
        ).first()

        if not bailleur:
            print(f"❌ Aucun bailleur avec le numéro {telephone}")
            return

        print(f"✅ Bailleur trouvé : {bailleur.nom}")

        # Chercher les messages envoyés à ce numéro
        messages = db.query(Message).filter(
            Message.whatsapp_id == telephone,
            Message.direction == "OUT"
        ).order_by(Message.created_at.desc()).all()

        if not messages:
            print(f"⚠️  Aucun message envoyé à ce numéro en base")
            print("    (Le message Twilio peut quand même avoir été envoyé)")
        else:
            print(f"✅ {len(messages)} message(s) envoyé(s) à ce bailleur :")
            for m in messages:
                print(f"\n   [{m.created_at.strftime('%d/%m %H:%M')}]")
                print(f"   {m.contenu[:150]}...")

    finally:
        db.close()


if __name__ == "__main__":
    import sys

    check_bailleurs()
    check_messages_recents()

    # Si un numéro est passé en argument, vérifier spécifiquement
    if len(sys.argv) > 1:
        telephone = sys.argv[1]
        check_message_bienvenue(telephone)
    else:
        print("\n💡 Pour vérifier un bailleur spécifique :")
        print("   python test_verify_bailleur.py +33600000001")
