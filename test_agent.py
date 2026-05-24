"""
Script de test simple pour l'Agent IA
Teste l'IA sans passer par WhatsApp
"""

import sys
from pathlib import Path
import asyncio

# Ajouter le dossier parent au path
sys.path.insert(0, str(Path(__file__).parent))

from app.core.agent import AIAgent
from app.database import SessionLocal
from app.models import Bailleur, Locataire, Paiement
from datetime import datetime


async def test_agent():
    """Test simple de l'Agent IA"""

    print("=" * 60)
    print("🧪 TEST DE L'AGENT IA")
    print("=" * 60)
    print()

    # Créer l'agent
    agent = AIAgent()

    # Préparer un contexte de test
    db = SessionLocal()

    try:
        # Récupérer le premier bailleur
        bailleur = db.query(Bailleur).first()

        if not bailleur:
            print("❌ Aucun bailleur trouvé en base de données")
            print("💡 Lancez d'abord : python init_db.py")
            return

        print(f"✅ Bailleur trouvé : {bailleur.nom}")
        print(f"📱 Téléphone : {bailleur.telephone}")
        print(f"🔑 Super user : {'OUI' if bailleur.is_superuser else 'NON'}")
        print()

        # Récupérer les locataires
        locataires = db.query(Locataire).filter(
            Locataire.bailleur_id == bailleur.id,
            Locataire.actif == True
        ).all()

        print(f"📋 Locataires : {len(locataires)}")

        # Récupérer les paiements du mois
        mois_actuel = datetime.now().month
        annee_actuelle = datetime.now().year

        paiements = db.query(Paiement).join(Locataire).filter(
            Locataire.bailleur_id == bailleur.id,
            Paiement.mois == mois_actuel,
            Paiement.annee == annee_actuelle
        ).all()

        # Construire le contexte
        context = {
            "user_type": "superuser" if bailleur.is_superuser else "bailleur",
            "bailleur_id": bailleur.id,
            "bailleur_nom": bailleur.nom,
            "is_admin": bailleur.is_superuser,
            "nb_locataires": len(locataires),
            "locataires": [
                {
                    "id": loc.id,
                    "nom": f"{loc.prenom} {loc.nom}",
                    "appartement": loc.appartement,
                    "loyer": loc.loyer_mensuel
                }
                for loc in locataires
            ],
            "stats": {
                "payes": sum(1 for p in paiements if p.statut.value == "PAYE"),
                "impayes": sum(1 for p in paiements if p.statut.value == "IMPAYE"),
                "total_attendu": sum(p.montant_du for p in paiements)
            }
        }

        print()
        print("-" * 60)
        print("📝 TEST 1 : Message simple")
        print("-" * 60)

        message = "Bonjour"
        print(f"💬 Vous : {message}")
        print()
        print("🤖 Agent IA en train de répondre...")

        try:
            response = await agent.process_message(
                user_message=message,
                context=context
            )

            print()
            print(f"✅ Réponse de l'IA :")
            print("-" * 60)
            print(response)
            print("-" * 60)

        except Exception as e:
            print()
            print(f"❌ ERREUR lors de l'appel à l'IA :")
            print(f"   {e}")
            print()
            import traceback
            traceback.print_exc()
            return

        # Test 2 : Question avec tools
        if bailleur.is_superuser:
            print()
            print("-" * 60)
            print("📝 TEST 2 : Question admin (utilise des tools)")
            print("-" * 60)

            message = "Liste tous les bailleurs"
            print(f"💬 Vous : {message}")
            print()
            print("🤖 Agent IA en train de répondre...")

            try:
                response = await agent.process_message(
                    user_message=message,
                    context=context
                )

                print()
                print(f"✅ Réponse de l'IA :")
                print("-" * 60)
                print(response)
                print("-" * 60)

            except Exception as e:
                print()
                print(f"❌ ERREUR lors de l'appel à l'IA :")
                print(f"   {e}")
                print()
                import traceback
                traceback.print_exc()

        else:
            print()
            print("-" * 60)
            print("📝 TEST 2 : Question sur les locataires")
            print("-" * 60)

            message = "Qui sont mes locataires ?"
            print(f"💬 Vous : {message}")
            print()
            print("🤖 Agent IA en train de répondre...")

            try:
                response = await agent.process_message(
                    user_message=message,
                    context=context
                )

                print()
                print(f"✅ Réponse de l'IA :")
                print("-" * 60)
                print(response)
                print("-" * 60)

            except Exception as e:
                print()
                print(f"❌ ERREUR lors de l'appel à l'IA :")
                print(f"   {e}")
                print()
                import traceback
                traceback.print_exc()

    finally:
        db.close()

    print()
    print("=" * 60)
    print("✅ Tests terminés !")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_agent())