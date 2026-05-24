#!/usr/bin/env python3
"""
Script de démarrage rapide pour Loyer Bot v2
"""

import sys
import os
from dotenv import load_dotenv
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def check_env():
    """Vérifie que les variables d'environnement sont configurées"""
    
    required_vars = [
        'DATABASE_URL',
        'ANTHROPIC_API_KEY',
        'TWILIO_ACCOUNT_SID',
        'TWILIO_AUTH_TOKEN',
        'TWILIO_WHATSAPP_NUMBER'
    ]
    
    env_path = Path('.env')
    if not env_path.exists():
        print("❌ Fichier .env non trouvé !")
        print("📝 Copiez .env.example vers .env et remplissez les valeurs")
        print("\nCommandes:")
        print("  cp .env.example .env")
        print("  nano .env  # ou votre éditeur préféré")
        sys.exit(1)
    

    load_dotenv()
    
    missing = []
    for var in required_vars:
        if not os.getenv(var):
            missing.append(var)
    
    if missing:
        print("❌ Variables d'environnement manquantes:")
        for var in missing:
            print(f"   - {var}")
        print("\n📝 Éditez votre fichier .env")
        sys.exit(1)
    
    print("✅ Configuration OK")


def init_database():
    """Initialise la base de données"""
    
    from app.database import init_db, engine
    from sqlalchemy import text
    
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        
        print("✅ Connexion à la base de données OK")
        init_db()
        print("✅ Tables créées")
        
    except Exception as e:
        print(f"❌ Erreur base de données: {e}")
        print("\n💡 Vérifiez que PostgreSQL est lancé et que DATABASE_URL est correct")
        sys.exit(1)


def create_superuser():
    """Créer le super user si besoin"""
    
    from app.database import SessionLocal
    from app.models import Bailleur
    from app.config import settings
    
    db = SessionLocal()
    
    try:
        # Compter les super users
        superuser_count = db.query(Bailleur).filter(
            Bailleur.is_superuser == True
        ).count()
        
        if superuser_count == 0:
            print("\n📝 Création du super administrateur...")
            
            # Utiliser ADMIN_PHONE si configuré
            if settings.ADMIN_PHONE:
                phone = settings.ADMIN_PHONE
                print(f"   Utilisation de ADMIN_PHONE: {phone}")
            else:
                phone = input("   Votre numéro (+33...): ") or "+33600000000"
            
            nom = input("   Votre nom: ") or "Admin"
            email = input("   Votre email: ") or "admin@loyerbot.com"
            
            superuser = Bailleur(
                nom=nom,
                email=email,
                telephone=phone,
                whatsapp_id=phone,
                is_superuser=True
            )
            
            db.add(superuser)
            db.commit()
            
            print(f"\n✅ Super Admin créé avec l'ID: {superuser.id}")
            print(f"📱 Numéro: {phone}")
            print(f"🔑 Vous avez accès à TOUTES les fonctions admin")
        else:
            print(f"✅ {superuser_count} super admin(s) déjà configuré(s)")
    
    finally:
        db.close()


def main():
    """Point d'entrée principal"""
    
    print("=" * 60)
    print("Loyer Bot v2 - Demarrage")
    print("Architecture modulaire avec Agent IA")
    print("=" * 60)
    print()
    
    check_env()
    init_database()
    create_superuser()
    
    print()
    print("=" * 60)
    print("Lancement du serveur...")
    print("=" * 60)
    print()
    
    import uvicorn
    from app.config import settings
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8001,
        reload=settings.DEBUG,
        log_level="info"
    )


if __name__ == "__main__":
    main()
