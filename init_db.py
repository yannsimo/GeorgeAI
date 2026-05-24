"""
Script d'initialisation de la base de données
"""
from app.database import engine, Base
from app.models import Bailleur, Locataire, Paiement, Message, ExtractionBail

def init_database():
    """Créer toutes les tables"""
    print("Création des tables...")
    Base.metadata.create_all(bind=engine)
    Bailleur.metadata.create_all(bind=engine)
    Locataire.metadata.create_all(bind=engine)
    Paiement.metadata.create_all(bind=engine)
    Message.metadata.create_all(bind=engine)
    ExtractionBail.metadata.create_all(bind=engine)
    print("✅ Tables créées avec succès!")

if __name__ == "__main__":
    init_database()