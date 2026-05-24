"""
Modèles de base de données - Version 3
Ajouts :
  - Appartement (table mère, héritage joint)
  - AppartementSolo (1 locataire, loyer/charges/dépôt ici)
  - AppartementColocation (N locataires)
  - ColocationPart (part individuelle par colocataire)
  - Garant (VISALE ou personne physique, optionnel par locataire)
  - Champs future-ready sur Locataire (date_naissance, profession, revenus_mensuels...)

Compatibilité : tous les champs existants de Locataire sont conservés.
Les nouvelles tables coexistent avec l'ancienne structure.

Tables futures prévues (à brancher sur les FKs déjà en place) :
  - EtatDesLieux       → appartement_id + locataire_id
  - AssuranceHabitation → locataire_id
  - HistoriqueLoyer    → appartement_id
  - Document           → locataire_id (nullable) + appartement_id (nullable)
"""

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum, Boolean, Text, LargeBinary
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime
import enum

Base = declarative_base()


# ─────────────────────────────────────────────────────────────
#  ENUM
# ─────────────────────────────────────────────────────────────

class StatutPaiement(str, enum.Enum):
    """Statuts possibles pour un paiement"""
    PAYE = "PAYE"
    IMPAYE = "IMPAYE"
    PARTIEL = "PARTIEL"
    EN_ATTENTE = "EN_ATTENTE"


class TypeGarant(str, enum.Enum):
    VISALE = "visale"
    PERSONNE_PHYSIQUE = "personne_physique"


# ─────────────────────────────────────────────────────────────
#  BAILLEUR
# ─────────────────────────────────────────────────────────────

class Bailleur(Base):
    """Propriétaire / bailleur"""
    __tablename__ = "bailleurs"

    id = Column(Integer, primary_key=True, index=True)
    nom = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    telephone = Column(String(20), nullable=False)
    whatsapp_id = Column(String(50), unique=True, nullable=True)
    iban = Column(String(34), nullable=True)

    is_superuser = Column(Boolean, default=False)
    actif = Column(Boolean, default=True)

    # Signature manuscrite
    signature_path = Column(String(255), nullable=True)
    signature_data = Column(LargeBinary, nullable=True)   # bytes — persiste sur Railway

    # Template de contrat de bail personnalisé
    contrat_template_text = Column(Text, nullable=True)
    contrat_template_path = Column(String(255), nullable=True)

    # Relations
    locataires = relationship("Locataire", back_populates="bailleur")
    appartements = relationship("Appartement", back_populates="bailleur")
    comptes_bridge = relationship("BailleurCompte", back_populates="bailleur")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  APPARTEMENT  (table mère — héritage joint)
# ─────────────────────────────────────────────────────────────

class Appartement(Base):
    """
    Table mère commune à AppartementSolo et AppartementColocation.
    Contient les données propres au bien immobilier.

    Héritage SQLAlchemy : joined table inheritance
      type = 'solo'       → AppartementSolo
      type = 'colocation' → AppartementColocation

    Champs future-ready (nullable) :
      dpe, annee_construction, nb_pieces, etage, chauffage,
      parking, cave, ascenseur, charges_type
    Branchements futurs :
      - EtatDesLieux      : appartement_id FK ici
      - HistoriqueLoyer   : appartement_id FK ici
      - Document          : appartement_id FK ici (nullable)
    """
    __tablename__ = "appartements"

    id = Column(Integer, primary_key=True, index=True)
    bailleur_id = Column(Integer, ForeignKey("bailleurs.id"), nullable=False)

    # Localisation
    adresse = Column(String(200), nullable=False)

    # Description du bien
    surface = Column(Float, nullable=True)
    type_bien = Column(String(50), nullable=True)   # studio, T1, T2, T3, maison...
    nb_pieces = Column(Integer, nullable=True)       # future-ready
    etage = Column(Integer, nullable=True)           # future-ready

    # Contrat
    type_bail = Column(String(20), nullable=True)           # meublé, non meublé
    modalites_paiement = Column(String(200), nullable=True)

    # Caractéristiques techniques — future-ready (toutes nullable)
    dpe = Column(String(1), nullable=True)              # A, B, C, D, E, F, G
    annee_construction = Column(Integer, nullable=True)
    chauffage = Column(String(50), nullable=True)       # individuel gaz, collectif...
    parking = Column(Boolean, nullable=True)
    cave = Column(Boolean, nullable=True)
    ascenseur = Column(Boolean, nullable=True)
    charges_type = Column(String(20), nullable=True)    # provision, forfait

    # Discriminateur d'héritage
    type = Column(String(20), nullable=False)           # 'solo' | 'colocation'

    actif = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relations
    bailleur = relationship("Bailleur", back_populates="appartements")

    __mapper_args__ = {
        "polymorphic_on": type,
        "polymorphic_identity": "appartement",
    }


# ─────────────────────────────────────────────────────────────
#  APPARTEMENT SOLO  (1 locataire)
# ─────────────────────────────────────────────────────────────

class AppartementSolo(Appartement):
    """
    Appartement à locataire unique.
    Les données financières du bail (loyer, charges, dépôt) sont ici.
    Le locataire garde date_debut_bail dans sa propre table.

    Un AppartementSolo ↔ un Locataire (one-to-one)
    """
    __tablename__ = "appartements_solo"

    id = Column(Integer, ForeignKey("appartements.id"), primary_key=True)

    # FK vers le locataire (unique → 1 locataire par appartement solo)
    locataire_id = Column(Integer, ForeignKey("locataires.id"), unique=True, nullable=True)

    # Données financières du bail
    loyer_mensuel = Column(Float, nullable=True)
    charges = Column(Float, default=0.0)
    depot_garantie = Column(Float, nullable=True)
    jour_echeance = Column(Integer, default=5)
    duree_bail_mois = Column(Integer, default=36)
    date_fin_bail = Column(DateTime, nullable=True)

    # Contrat généré
    contrat_path = Column(String(500), nullable=True)

    # Relations
    locataire = relationship(
        "Locataire",
        back_populates="appartement_solo",
        foreign_keys=[locataire_id],
    )

    __mapper_args__ = {"polymorphic_identity": "solo"}


# ─────────────────────────────────────────────────────────────
#  APPARTEMENT COLOCATION  (N locataires)
# ─────────────────────────────────────────────────────────────

class AppartementColocation(Appartement):
    """
    Appartement en colocation.
    Chaque colocataire a sa propre part via ColocationPart.

    Un AppartementColocation → N ColocationPart
    Un Locataire → 1 ColocationPart max
    """
    __tablename__ = "appartements_colocation"

    id = Column(Integer, ForeignKey("appartements.id"), primary_key=True)

    nb_chambres = Column(Integer, nullable=True)
    loyer_total = Column(Float, nullable=True)       # informatif
    charges_totales = Column(Float, nullable=True)   # informatif
    jour_echeance = Column(Integer, default=5)

    # Relations
    parts = relationship("ColocationPart", back_populates="appartement_colocation")

    __mapper_args__ = {"polymorphic_identity": "colocation"}


# ─────────────────────────────────────────────────────────────
#  COLOCATION PART  (part individuelle d'un colocataire)
# ─────────────────────────────────────────────────────────────

class ColocationPart(Base):
    """
    Part individuelle d'un colocataire dans un appartement en colocation.
    Contient le loyer propre à ce colocataire, son dépôt de garantie, etc.
    Un Locataire ne peut avoir qu'une seule ColocationPart (unique sur locataire_id).
    """
    __tablename__ = "colocation_parts"

    id = Column(Integer, primary_key=True, index=True)
    appartement_colocation_id = Column(
        Integer, ForeignKey("appartements_colocation.id"), nullable=False
    )
    locataire_id = Column(
        Integer, ForeignKey("locataires.id"), unique=True, nullable=False
    )

    # Données financières propres à ce colocataire
    loyer_part = Column(Float, nullable=False)
    charges_part = Column(Float, default=0.0)
    depot_garantie = Column(Float, nullable=True)
    duree_bail_mois = Column(Integer, default=36)
    date_fin_bail = Column(DateTime, nullable=True)

    # Contrat individuel du colocataire
    contrat_path = Column(String(500), nullable=True)

    # Relations
    appartement_colocation = relationship(
        "AppartementColocation", back_populates="parts"
    )
    locataire = relationship("Locataire", back_populates="colocation_part")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  GARANT  (optionnel — VISALE ou personne physique)
# ─────────────────────────────────────────────────────────────

class Garant(Base):
    """
    Garant optionnel d'un locataire.
    type = 'visale'            → champs VISALE remplis
    type = 'personne_physique' → champs personne remplis

    Un Locataire → 0 ou 1 Garant (unique sur locataire_id)
    """
    __tablename__ = "garants"

    id = Column(Integer, primary_key=True, index=True)
    locataire_id = Column(
        Integer, ForeignKey("locataires.id"), unique=True, nullable=False
    )
    type = Column(Enum(TypeGarant), nullable=False)

    # ── Champs VISALE ──────────────────────────────────────
    visale_numero = Column(String(50), nullable=True)
    visale_date_validite = Column(DateTime, nullable=True)

    # ── Champs personne physique ───────────────────────────
    nom = Column(String(100), nullable=True)
    prenom = Column(String(100), nullable=True)
    telephone = Column(String(20), nullable=True)
    email = Column(String(100), nullable=True)
    adresse = Column(String(200), nullable=True)
    date_naissance = Column(DateTime, nullable=True)
    lien_avec_locataire = Column(String(50), nullable=True)  # père, mère, employeur...
    revenus_mensuels = Column(Float, nullable=True)

    # Relations
    locataire = relationship("Locataire", back_populates="garant")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  LOCATAIRE  (mis à jour)
# ─────────────────────────────────────────────────────────────

class Locataire(Base):
    """
    Locataire.
    COMPATIBILITÉ : tous les anciens champs sont conservés.
    Nouveaux champs ajoutés (nullable) : date_naissance, nationalite,
      profession, employeur, revenus_mensuels.
    Nouvelles relations : appartement_solo, colocation_part, garant.

    Branchements futurs :
      - AssuranceHabitation : locataire_id FK ici
      - Document            : locataire_id FK ici (nullable)
    """
    __tablename__ = "locataires"

    id = Column(Integer, primary_key=True, index=True)
    bailleur_id = Column(Integer, ForeignKey("bailleurs.id"), nullable=False)

    # ── Informations personnelles ──────────────────────────
    nom = Column(String(100), nullable=False)
    prenom = Column(String(100), nullable=True)
    telephone = Column(String(20), nullable=False)
    whatsapp_id = Column(String(50), unique=True, nullable=True)
    email = Column(String(100), nullable=True)
    iban = Column(String(34), nullable=True)

    # Champs personnels future-ready (nullable — ne cassent rien)
    date_naissance = Column(DateTime, nullable=True)
    nationalite = Column(String(50), nullable=True)
    profession = Column(String(100), nullable=True)
    employeur = Column(String(100), nullable=True)
    revenus_mensuels = Column(Float, nullable=True)

    # ── Informations du logement (conservées pour compatibilité) ──
    adresse = Column(String(200), nullable=False)
    appartement = Column(String(50), nullable=True)
    surface = Column(Float, nullable=True)

    # ── Informations financières (conservées pour compatibilité) ──
    loyer_mensuel = Column(Float, nullable=False)
    charges = Column(Float, default=0.0)
    depot_garantie = Column(Float, nullable=True)
    jour_echeance = Column(Integer, default=5)

    # ── Informations du bail (conservées pour compatibilité) ──────
    date_debut_bail = Column(DateTime, nullable=False)
    date_fin_bail = Column(DateTime, nullable=True)
    duree_bail_mois = Column(Integer, default=36)

    contrat_bail_url = Column(String(500), nullable=True)
    contrat_path = Column(String(500), nullable=True)
    actif = Column(Boolean, default=True)

    # ── Relations existantes ───────────────────────────────
    bailleur = relationship("Bailleur", back_populates="locataires")
    paiements = relationship("Paiement", back_populates="locataire")

    # ── Nouvelles relations ────────────────────────────────
    appartement_solo = relationship(
        "AppartementSolo",
        back_populates="locataire",
        uselist=False,
        foreign_keys="AppartementSolo.locataire_id",
    )
    colocation_part = relationship(
        "ColocationPart",
        back_populates="locataire",
        uselist=False,
    )
    garant = relationship(
        "Garant",
        back_populates="locataire",
        uselist=False,
    )

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  PAIEMENT  (inchangé)
# ─────────────────────────────────────────────────────────────

class Paiement(Base):
    """Paiement de loyer"""
    __tablename__ = "paiements"

    id = Column(Integer, primary_key=True, index=True)
    locataire_id = Column(Integer, ForeignKey("locataires.id"), nullable=False)

    mois = Column(Integer, nullable=False)   # 1-12
    annee = Column(Integer, nullable=False)

    montant_du = Column(Float, nullable=False)
    montant_paye = Column(Float, default=0.0)

    statut = Column(Enum(StatutPaiement), default=StatutPaiement.IMPAYE)

    date_paiement = Column(DateTime, nullable=True)
    transaction_id = Column(String(100), nullable=True)
    nom_emetteur = Column(String(100), nullable=True)
    iban_emetteur = Column(String(34), nullable=True)

    score_confiance = Column(Integer, default=0)
    valide_manuellement = Column(Boolean, default=False)

    locataire = relationship("Locataire", back_populates="paiements")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  MESSAGE  (inchangé)
# ─────────────────────────────────────────────────────────────

class Message(Base):
    """Historique des messages WhatsApp"""
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, index=True)
    whatsapp_id = Column(String(50), nullable=False)
    direction = Column(String(10), nullable=False)   # "IN" ou "OUT"
    contenu = Column(Text, nullable=False)
    message_sid = Column(String(100), unique=True, nullable=True)
    statut = Column(String(20), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  BAILLEUR COMPTE  (inchangé)
# ─────────────────────────────────────────────────────────────

class BailleurCompte(Base):
    """Tokens Bridge API par bailleur"""
    __tablename__ = "bailleur_comptes"

    id = Column(Integer, primary_key=True, index=True)
    bailleur_id = Column(Integer, ForeignKey("bailleurs.id"), nullable=False)

    bridge_user_uuid = Column(String(100), nullable=True)
    access_token = Column(Text, nullable=True)
    refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)

    bridge_item_id = Column(Integer, nullable=True)
    bridge_account_id = Column(Integer, nullable=True)

    statut = Column(String(20), default="pending")
    derniere_synchro = Column(DateTime, nullable=True)

    bailleur = relationship("Bailleur", back_populates="comptes_bridge")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  EXTRACTION BAIL  (inchangé)
# ─────────────────────────────────────────────────────────────

class ExtractionBail(Base):
    """Log des extractions de contrats de bail"""
    __tablename__ = "extractions_bail"

    id = Column(Integer, primary_key=True, index=True)
    bailleur_id = Column(Integer, ForeignKey("bailleurs.id"), nullable=False)

    donnees_extraites = Column(Text, nullable=False)   # JSON
    validee = Column(Boolean, default=False)
    locataire_id = Column(Integer, ForeignKey("locataires.id"), nullable=True)
    pdf_url = Column(String(500), nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────────────────────
#  TABLES FUTURES  (à implémenter ultérieurement)
#
#  class EtatDesLieux(Base):
#      __tablename__ = "etats_des_lieux"
#      appartement_id = Column(Integer, ForeignKey("appartements.id"))
#      locataire_id   = Column(Integer, ForeignKey("locataires.id"))
#      type = ('entree' | 'sortie')
#      date, commentaires, photos_urls, signe_bailleur, signe_locataire
#
#  class AssuranceHabitation(Base):
#      __tablename__ = "assurances_habitation"
#      locataire_id   = Column(Integer, ForeignKey("locataires.id"))
#      compagnie, numero_contrat, date_debut, date_fin
#
#  class HistoriqueLoyer(Base):
#      __tablename__ = "historique_loyers"
#      appartement_id = Column(Integer, ForeignKey("appartements.id"))
#      ancien_loyer, nouveau_loyer, taux_irl, date_revision
#
#  class Document(Base):
#      __tablename__ = "documents"
#      locataire_id   = Column(Integer, ForeignKey("locataires.id"), nullable=True)
#      appartement_id = Column(Integer, ForeignKey("appartements.id"), nullable=True)
#      type = ('cni','bulletin_salaire','avis_imposition','contrat_bail','quittance',...)
#      fichier_path, date_ajout
# ─────────────────────────────────────────────────────────────
