"""
Registre central de tous les tools disponibles pour l'Agent IA
"""

from app.tools.database_tools import (
    get_locataires_tool,
    get_paiements_tool,
    create_locataire_tool,
    update_locataire_tool,
    update_paiement_tool,
    get_stats_tool,
    get_locataire_profile_tool,
)
from app.tools.whatsapp_tools import (
    send_whatsapp_tool,
    send_template_whatsapp_tool
)
from app.tools.email_tools import (
    send_email_tool,
    send_receipt_email_tool,
    generate_bail_contract_tool,
    send_bail_contract_email_tool,
    check_template_missing_fields_tool,
)
from app.tools.contract_template_tools import (
    save_contract_template_tool,
    delete_contract_template_tool,
)
from app.tools.admin_tools import (
    create_bailleur_tool,
    list_all_bailleurs_tool,
    disable_bailleur_tool,
    delete_bailleur_tool,
    delete_locataire_tool
)
from app.tools.bank_tools import connect_bank_account_tool
from app.tools.signature_tools import save_signature_tool
from app.tools.excel_tools import generate_excel_tool
from app.tools.locataire_tools import (
    get_my_payment_status_tool,
    send_my_receipt_tool,
    notify_payment_made_tool,
)
from app.tools.irl_tools import update_loyer_irl_tool
from app.tools.garant_tools import create_garant_tool, get_garant_tool


# Registre global de tous les tools
TOOLS_REGISTRY = {
    # DATABASE TOOLS
    "get_locataires": {
        "function": get_locataires_tool,
        "description": "Récupère la liste des locataires d'un bailleur",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur"
                },
                "actifs_seulement": {
                    "type": "boolean",
                    "description": "Filtrer uniquement les locataires actifs",
                    "default": True
                }
            },
            "required": ["bailleur_id"]
        }
    },
    
    "get_paiements": {
        "function": get_paiements_tool,
        "description": "Récupère les paiements pour un bailleur ou un locataire spécifique",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur"
                },
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire (optionnel)"
                },
                "mois": {
                    "type": "integer",
                    "description": "Mois (1-12, optionnel)"
                },
                "annee": {
                    "type": "integer",
                    "description": "Année (optionnel)"
                },
                "statut": {
                    "type": "string",
                    "enum": ["PAYE", "IMPAYE", "PARTIEL"],
                    "description": "Filtrer par statut (optionnel)"
                }
            },
            "required": ["bailleur_id"]
        }
    },
    
    "create_locataire": {
        "function": create_locataire_tool,
        "description": "Crée un nouveau locataire et son appartement associé (AppartementSolo). Fournir le maximum d'informations pour éviter des questions futures lors de la génération du bail.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur"
                },
                "nom": {
                    "type": "string",
                    "description": "Nom du locataire"
                },
                "prenom": {
                    "type": "string",
                    "description": "Prénom du locataire"
                },
                "telephone": {
                    "type": "string",
                    "description": "Numéro de téléphone (format +33...)"
                },
                "email": {
                    "type": "string",
                    "description": "Adresse email du locataire"
                },
                "adresse": {
                    "type": "string",
                    "description": "Adresse complète du logement"
                },
                "appartement": {
                    "type": "string",
                    "description": "Numéro ou nom de l'appartement (ex: Apt 3B)"
                },
                "loyer_mensuel": {
                    "type": "number",
                    "description": "Montant du loyer mensuel (hors charges)"
                },
                "charges": {
                    "type": "number",
                    "description": "Montant des charges mensuelles"
                },
                "depot_garantie": {
                    "type": "number",
                    "description": "Montant du dépôt de garantie"
                },
                "jour_echeance": {
                    "type": "integer",
                    "description": "Jour du mois pour l'échéance du loyer (1-31)"
                },
                "duree_bail_mois": {
                    "type": "integer",
                    "description": "Durée du bail en mois (par défaut 36)"
                },
                "surface": {
                    "type": "number",
                    "description": "Surface du logement en m²"
                },
                "type_bien": {
                    "type": "string",
                    "description": "Type de bien (studio, T1, T2, T3, maison...)"
                },
                "type_bail": {
                    "type": "string",
                    "description": "Type de bail (meublé, non meublé)"
                },
                "modalites_paiement": {
                    "type": "string",
                    "description": "Modalités de paiement (ex: virement bancaire le 5 du mois)"
                },
                "date_naissance": {
                    "type": "string",
                    "description": "Date de naissance du locataire (format JJ/MM/AAAA)"
                },
                "nationalite": {
                    "type": "string",
                    "description": "Nationalité du locataire"
                },
                "profession": {
                    "type": "string",
                    "description": "Profession du locataire"
                },
                "employeur": {
                    "type": "string",
                    "description": "Nom de l'employeur du locataire"
                },
                "revenus_mensuels": {
                    "type": "number",
                    "description": "Revenus mensuels nets du locataire"
                }
            },
            "required": ["bailleur_id", "nom", "telephone", "adresse", "loyer_mensuel", "jour_echeance"]
        }
    },
    
    "get_locataire_profile": {
        "function": get_locataire_profile_tool,
        "description": "Retourne le profil complet d'un locataire : infos personnelles, logement, garant, historique paiements (6 mois) et bilan. À appeler quand le bailleur demande des infos détaillées sur un locataire.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire"
                }
            },
            "required": ["locataire_id"]
        }
    },

    "update_locataire": {
        "function": update_locataire_tool,
        "description": "Met à jour les informations d'un locataire existant. Tous les champs sont optionnels — seuls les champs fournis sont modifiés. Synchronise aussi l'AppartementSolo si existant.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {"type": "integer", "description": "ID du locataire à modifier"},
                "nom": {"type": "string", "description": "Nouveau nom"},
                "prenom": {"type": "string", "description": "Nouveau prénom"},
                "telephone": {"type": "string", "description": "Nouveau téléphone (format +33...)"},
                "email": {"type": "string", "description": "Nouvel email"},
                "iban": {"type": "string", "description": "Nouvel IBAN"},
                "date_naissance": {"type": "string", "description": "Date de naissance (JJ/MM/AAAA)"},
                "nationalite": {"type": "string", "description": "Nationalité"},
                "profession": {"type": "string", "description": "Profession"},
                "employeur": {"type": "string", "description": "Employeur"},
                "revenus_mensuels": {"type": "number", "description": "Revenus mensuels nets"},
                "adresse": {"type": "string", "description": "Nouvelle adresse du logement"},
                "appartement": {"type": "string", "description": "Numéro ou nom de l'appartement"},
                "surface": {"type": "number", "description": "Surface en m²"},
                "loyer_mensuel": {"type": "number", "description": "Nouveau loyer mensuel"},
                "charges": {"type": "number", "description": "Nouvelles charges mensuelles"},
                "depot_garantie": {"type": "number", "description": "Dépôt de garantie"},
                "jour_echeance": {"type": "integer", "description": "Jour d'échéance (1-31)"},
                "duree_bail_mois": {"type": "integer", "description": "Durée du bail en mois"},
                "date_fin_bail": {"type": "string", "description": "Date de fin du bail (JJ/MM/AAAA)"},
                "type_bien": {"type": "string", "description": "Type de bien (studio, T1, T2...)"},
                "type_bail": {"type": "string", "description": "Type de bail (meublé, non meublé)"},
                "modalites_paiement": {"type": "string", "description": "Modalités de paiement"}
            },
            "required": ["locataire_id"]
        }
    },

    "update_paiement": {
        "function": update_paiement_tool,
        "description": "Met à jour un paiement (marquer comme payé, partiel, etc.)",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "paiement_id": {
                    "type": "integer",
                    "description": "ID du paiement"
                },
                "montant_paye": {
                    "type": "number",
                    "description": "Montant payé"
                },
                "statut": {
                    "type": "string",
                    "enum": ["PAYE", "IMPAYE", "PARTIEL"],
                    "description": "Nouveau statut"
                },
                "date_paiement": {
                    "type": "string",
                    "description": "Date du paiement (YYYY-MM-DD)"
                }
            },
            "required": ["paiement_id"]
        }
    },
    
    "get_stats": {
        "function": get_stats_tool,
        "description": "Récupère les statistiques de paiements",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur"
                },
                "mois": {
                    "type": "integer",
                    "description": "Mois (optionnel)"
                },
                "annee": {
                    "type": "integer",
                    "description": "Année (optionnel)"
                }
            },
            "required": ["bailleur_id"]
        }
    },
    
    # WHATSAPP TOOLS
    "send_whatsapp": {
        "function": send_whatsapp_tool,
        "description": "Envoie un message WhatsApp",
        "needs_context": False,
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {
                    "type": "string",
                    "description": "Numéro du destinataire (format +33...)"
                },
                "message": {
                    "type": "string",
                    "description": "Contenu du message"
                }
            },
            "required": ["to", "message"]
        }
    },
    
    "send_template_whatsapp": {
        "function": send_template_whatsapp_tool,
        "description": "Envoie un message WhatsApp pré-formaté",
        "needs_context": False,
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {
                    "type": "string",
                    "description": "Numéro du destinataire"
                },
                "template": {
                    "type": "string",
                    "enum": ["payment_received", "payment_reminder", "payment_late"],
                    "description": "Type de template"
                },
                "data": {
                    "type": "object",
                    "description": "Données pour remplir le template"
                }
            },
            "required": ["to", "template", "data"]
        }
    },
    
    # EMAIL TOOLS
    "send_email": {
        "function": send_email_tool,
        "description": "Envoie un email",
        "needs_context": False,
        "input_schema": {
            "type": "object",
            "properties": {
                "to": {
                    "type": "string",
                    "description": "Email du destinataire"
                },
                "subject": {
                    "type": "string",
                    "description": "Sujet de l'email"
                },
                "body": {
                    "type": "string",
                    "description": "Contenu de l'email"
                }
            },
            "required": ["to", "subject", "body"]
        }
    },
    
    "send_receipt_email": {
        "function": send_receipt_email_tool,
        "description": "Envoie une quittance de loyer par email",
        "needs_context": False,
        "input_schema": {
            "type": "object",
            "properties": {
                "paiement_id": {
                    "type": "integer",
                    "description": "ID du paiement"
                },
                "to_email": {
                    "type": "string",
                    "description": "Email du locataire"
                }
            },
            "required": ["paiement_id", "to_email"]
        }
    },

    "generate_bail_contract": {
        "function": generate_bail_contract_tool,
        "description": (
            "Génère le contrat de bail d'un locataire dans le format demandé (PDF ou DOCX) et l'affiche sous forme d'aperçu. "
            "Ne l'envoie PAS par email — propose ensuite l'envoi via send_bail_contract_email. "
            "Appeler après avoir collecté les informations manquantes (type_bien, surface, modalites_paiement, etc.)."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire"
                },
                "output_format": {
                    "type": "string",
                    "enum": ["pdf", "docx"],
                    "description": "Format du contrat : 'pdf' (standard) ou 'docx' (Word modifiable). Défaut: 'pdf'."
                },
                "use_template": {
                    "type": "boolean",
                    "description": (
                        "True (défaut) : utilise le template personnalisé du bailleur s'il existe. "
                        "False : utilise toujours le modèle standard, même si un template est enregistré."
                    )
                },
                "extra_info": {
                    "type": "object",
                    "description": (
                        "Informations complémentaires collectées auprès du bailleur avant génération. "
                        "Propriétés possibles : "
                        "type_bien (ex: 'appartement T2', 'maison', 'studio'), "
                        "surface_m2 (nombre), "
                        "modalites_paiement (ex: 'virement bancaire le 5 du mois'), "
                        "depot_garantie (nombre, si pas en DB), "
                        "type_bail (ex: 'meublé', 'non meublé')."
                    ),
                    "properties": {
                        "type_bien": {"type": "string"},
                        "surface_m2": {"type": "number"},
                        "modalites_paiement": {"type": "string"},
                        "depot_garantie": {"type": "number"},
                        "type_bail": {"type": "string"}
                    }
                }
            },
            "required": ["locataire_id", "output_format"]
        }
    },

    "send_bail_contract_email": {
        "function": send_bail_contract_email_tool,
        "description": (
            "Envoie par email le contrat de bail précédemment généré avec generate_bail_contract. "
            "Appeler uniquement après generate_bail_contract, quand le bailleur confirme l'envoi."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire (même que celui utilisé dans generate_bail_contract)"
                }
            },
            "required": ["locataire_id"]
        }
    },

    "check_template_missing_fields": {
        "function": check_template_missing_fields_tool,
        "description": (
            "Analyse le template de contrat du bailleur et les données du locataire en DB, "
            "puis retourne la liste des champs présents dans le template qui manquent et doivent être collectés "
            "auprès du bailleur avant de générer le contrat. "
            "Appeler après le choix 'modèle personnalisé' et avant de poser les questions au bailleur."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire pour lequel on va générer le contrat"
                }
            },
            "required": ["locataire_id"]
        }
    },

    # CONTRACT TEMPLATE TOOLS
    "save_contract_template": {
        "function": save_contract_template_tool,
        "description": (
            "Enregistre le modèle de contrat de bail personnalisé du bailleur. "
            "Accepte un PDF, une image ou du texte envoyé via WhatsApp. "
            "Appeler quand le bailleur envoie son propre modèle/template de contrat."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "media_url": {
                    "type": "string",
                    "description": "URL Twilio du fichier PDF ou image du contrat modèle"
                },
                "text": {
                    "type": "string",
                    "description": "Texte du contrat si envoyé directement en message WhatsApp"
                }
            },
            "required": []
        }
    },

    "delete_contract_template": {
        "function": delete_contract_template_tool,
        "description": (
            "Supprime le modèle de contrat personnalisé du bailleur. "
            "Après suppression, le modèle par défaut sera utilisé."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },

    # ADMIN TOOLS (superuser uniquement)
    "create_bailleur": {
        "function": create_bailleur_tool,
        "description": "Crée un nouveau bailleur sur la plateforme et lui envoie un message de bienvenue (SUPER ADMIN uniquement)",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "nom": {
                    "type": "string",
                    "description": "Nom complet du bailleur"
                },
                "telephone": {
                    "type": "string",
                    "description": "Numéro de téléphone WhatsApp (format +33...)"
                },
                "email": {
                    "type": "string",
                    "description": "Adresse email du bailleur"
                },
                "is_superuser": {
                    "type": "boolean",
                    "description": "Donner les droits super administrateur (défaut: false)",
                    "default": False
                }
            },
            "required": ["nom", "telephone", "email"]
        }
    },

    "list_all_bailleurs": {
        "function": list_all_bailleurs_tool,
        "description": "Liste tous les bailleurs inscrits sur la plateforme avec leurs statistiques (SUPER ADMIN uniquement)",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "actifs_seulement": {
                    "type": "boolean",
                    "description": "Filtrer uniquement les bailleurs actifs",
                    "default": True
                }
            },
            "required": []
        }
    },

    "disable_bailleur": {
        "function": disable_bailleur_tool,
        "description": "Désactive temporairement un bailleur et lui envoie une notification (SUPER ADMIN uniquement)",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur à désactiver"
                },
                "raison": {
                    "type": "string",
                    "description": "Raison de la désactivation (optionnel)"
                }
            },
            "required": ["bailleur_id"]
        }
    },

    "delete_bailleur": {
        "function": delete_bailleur_tool,
        "description": "Supprime ou archive un bailleur (SUPER ADMIN uniquement). Impossible si le bailleur a des locataires actifs.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur à supprimer"
                },
                "definitif": {
                    "type": "boolean",
                    "description": "Si true, suppression définitive. Sinon, archivage.",
                    "default": False
                }
            },
            "required": ["bailleur_id"]
        }
    },

    "delete_locataire": {
        "function": delete_locataire_tool,
        "description": "Désactive un locataire et lui envoie une notification de fin de bail",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire à désactiver"
                },
                "raison": {
                    "type": "string",
                    "description": "Raison de la résiliation (optionnel)"
                }
            },
            "required": ["locataire_id"]
        }
    },

    # LOCATAIRE TOOLS (accessibles uniquement aux locataires)
    "get_my_payment_status": {
        "function": get_my_payment_status_tool,
        "description": "Retourne le statut de paiement du locataire pour le mois en cours et l'historique des 5 derniers mois.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "send_my_receipt": {
        "function": send_my_receipt_tool,
        "description": "Envoie la quittance du dernier loyer payé à l'adresse email du locataire.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },
    "notify_payment_made": {
        "function": notify_payment_made_tool,
        "description": "Notifie le bailleur que le locataire déclare avoir effectué son paiement de loyer.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "montant": {
                    "type": "number",
                    "description": "Montant du paiement en euros"
                },
                "date_virement": {
                    "type": "string",
                    "description": "Date du virement (format DD/MM/YYYY, optionnel)"
                }
            },
            "required": ["montant"]
        }
    },

    # IRL TOOLS
    "update_loyer_irl": {
        "function": update_loyer_irl_tool,
        "description": (
            "Révise le loyer de tous les locataires actifs selon le taux IRL (Indice de Référence des Loyers). "
            "Met à jour la base de données et notifie chaque locataire par WhatsApp."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "taux_augmentation": {
                    "type": "number",
                    "description": "Taux d'augmentation en pourcentage (ex: 2.47 pour +2,47%)"
                },
                "trimestre_reference": {
                    "type": "string",
                    "description": "Trimestre IRL de référence INSEE (ex: '2024-T3', optionnel)"
                }
            },
            "required": ["taux_augmentation"]
        }
    },

    # EXCEL TOOLS
    "generate_excel": {
        "function": generate_excel_tool,
        "description": (
            "Génère un fichier Excel complet de synthèse de gestion locative "
            "(locataires, paiements, statistiques, bilan annuel) et l'envoie par email au bailleur. "
            "Appeler quand le bailleur demande un export, un bilan, un rapport ou un fichier Excel."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": []
        }
    },

    # SIGNATURE TOOLS
    "save_signature": {
        "function": save_signature_tool,
        "description": "Enregistre la signature du bailleur depuis une image envoyée via WhatsApp. "
                       "À appeler dès qu'une image est reçue et que la signature n'est pas encore enregistrée.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "media_url": {
                    "type": "string",
                    "description": "URL Twilio de l'image de signature (MediaUrl0)"
                }
            },
            "required": ["media_url"]
        }
    },

    # BANK TOOLS
    "connect_bank_account": {
        "function": connect_bank_account_tool,
        "description": (
            "Génère un lien pour que le bailleur connecte son compte bancaire via "
            "Open Banking (Bridge API). Permet la détection automatique des paiements de loyer."
        ),
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "bailleur_id": {
                    "type": "integer",
                    "description": "ID du bailleur qui veut connecter sa banque"
                }
            },
            "required": ["bailleur_id"]
        }
    },

    # GARANT TOOLS
    "create_garant": {
        "function": create_garant_tool,
        "description": "Crée ou met à jour le garant d'un locataire (VISALE ou personne physique). Appeler quand le bailleur mentionne un garant pour un locataire.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire"
                },
                "type_garant": {
                    "type": "string",
                    "description": "Type de garant : 'visale' ou 'personne_physique'"
                },
                "visale_numero": {
                    "type": "string",
                    "description": "Numéro de visa VISALE (si type=visale)"
                },
                "visale_date_validite": {
                    "type": "string",
                    "description": "Date de validité VISALE (format JJ/MM/AAAA)"
                },
                "nom": {"type": "string", "description": "Nom du garant (si personne physique)"},
                "prenom": {"type": "string", "description": "Prénom du garant"},
                "telephone": {"type": "string", "description": "Téléphone du garant"},
                "email": {"type": "string", "description": "Email du garant"},
                "adresse": {"type": "string", "description": "Adresse du garant"},
                "date_naissance": {"type": "string", "description": "Date de naissance (JJ/MM/AAAA)"},
                "lien_avec_locataire": {"type": "string", "description": "Lien avec le locataire (père, mère, employeur...)"},
                "revenus_mensuels": {"type": "number", "description": "Revenus mensuels nets du garant"}
            },
            "required": ["locataire_id", "type_garant"]
        }
    },

    "get_garant": {
        "function": get_garant_tool,
        "description": "Récupère les informations du garant d'un locataire.",
        "needs_context": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "locataire_id": {
                    "type": "integer",
                    "description": "ID du locataire"
                }
            },
            "required": ["locataire_id"]
        }
    }
}


def get_tool(tool_name: str):
    """Récupère un tool par son nom"""
    return TOOLS_REGISTRY.get(tool_name)


def list_tools():
    """Liste tous les tools disponibles"""
    return list(TOOLS_REGISTRY.keys())
