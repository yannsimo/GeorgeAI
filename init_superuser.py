#!/usr/bin/env python3
"""
Crée le super administrateur à partir des variables d'environnement.
Utilisation :
  python init_superuser.py

Variables requises :
  ADMIN_PHONE  → numéro WhatsApp du super admin (ex: +33612345678)
  ADMIN_NAME   → nom affiché (ex: "Jean Dupont")
  ADMIN_EMAIL  → email (ex: "admin@mondomaine.com")

Si un superuser existe déjà, le script s'arrête sans rien modifier.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()


def main():
    # ── Vérifier les variables ──────────────────────────────────────────
    phone = os.getenv("ADMIN_PHONE", "").strip()
    name  = os.getenv("ADMIN_NAME", "Admin").strip()
    email = os.getenv("ADMIN_EMAIL", "").strip()

    if not phone:
        print("ERREUR : ADMIN_PHONE non défini.")
        print("Ajoutez ADMIN_PHONE dans vos variables d'environnement Railway.")
        sys.exit(1)

    if not email:
        print("ERREUR : ADMIN_EMAIL non défini.")
        print("Ajoutez ADMIN_EMAIL dans vos variables d'environnement Railway.")
        sys.exit(1)

    # ── Initialiser la DB ───────────────────────────────────────────────
    from app.database import init_db, SessionLocal
    from app.models import Bailleur

    init_db()

    db = SessionLocal()
    try:
        existing = db.query(Bailleur).filter(Bailleur.is_superuser == True).first()
        if existing:
            print(f"Super admin déjà existant : {existing.nom} ({existing.telephone})")
            print("Aucune modification effectuée.")
            return

        superuser = Bailleur(
            nom=name,
            email=email,
            telephone=phone,
            whatsapp_id=phone,
            is_superuser=True,
            actif=True,
        )
        db.add(superuser)
        db.commit()
        db.refresh(superuser)

        print("=" * 50)
        print("Super Admin créé avec succès !")
        print(f"  ID       : {superuser.id}")
        print(f"  Nom      : {superuser.nom}")
        print(f"  Téléphone: {superuser.telephone}")
        print(f"  Email    : {superuser.email}")
        print("=" * 50)
        print("Envoyez 'Bonjour' depuis ce numéro WhatsApp pour commencer.")

    except Exception as e:
        db.rollback()
        print(f"ERREUR lors de la création : {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
