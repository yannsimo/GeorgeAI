# 🏠 Loyer Bot v2 - Architecture Modulaire

Application de gestion locative automatisée avec Agent IA, WhatsApp et notifications automatiques.

---

## 🎯 Nouveautés v2

✅ **Agent IA avec Tool Calling** - L'IA décide et agit de manière autonome  
✅ **Gestion Admin des bailleurs** - Créer/Désactiver/Supprimer  
✅ **Notifications automatiques** - Événements déclenchés automatiquement  
✅ **Architecture modulaire** - Ajouter une API = 3 fichiers maximum  
✅ **Super User** - Accès admin complet à toute la plateforme  

---

## 📦 Contenu

### 📂 Structure des fichiers

```
loyer-bot-v2-complet/
├── app/
│   ├── core/
│   │   ├── agent.py                → Agent IA central
│   │   └── tools_registry.py      → Registre des tools
│   │
│   ├── tools/
│   │   ├── database_tools.py      → CRUD base de données
│   │   ├── admin_tools.py         → Gestion admin bailleurs
│   │   ├── whatsapp_tools.py      → Actions WhatsApp
│   │   └── email_tools.py         → Actions Email
│   │
│   ├── services/
│   │   ├── whatsapp_service.py    → Service Twilio
│   │   └── email_service.py       → Service SendGrid
│   │
│   ├── routers/
│   │   └── whatsapp.py            → Webhook WhatsApp
│   │
│   ├── events/
│   │   ├── triggers.py            → Déclencheurs d'événements
│   │   └── handlers.py            → Gestionnaires d'événements
│   │
│   ├── models.py                  → Modèles SQLAlchemy
│   ├── config.py                  → Configuration
│   ├── database.py                → Connexion DB
│   └── main.py                    → App FastAPI
│
├── start.py                       → Script de démarrage
├── requirements.txt
└── .env.example
```

**Total : 20 fichiers Python** ✅

---

## 🚀 Installation Rapide

### 1️⃣ Installation des dépendances

```bash
pip install -r requirements.txt
```

### 2️⃣ Configuration

```bash
# Copier le fichier de configuration
cp .env.example .env

# Éditer avec vos clés
nano .env
```

Remplissez :
- `DATABASE_URL` - PostgreSQL
- `ANTHROPIC_API_KEY` - Claude AI
- `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_NUMBER`

### 3️⃣ Créer la base de données

```bash
createdb loyer_bot
```

### 4️⃣ Lancer l'application

```bash
python start.py
```

Le script va :
- ✅ Vérifier la configuration
- ✅ Initialiser la base de données
- ✅ Créer le super admin
- ✅ Démarrer le serveur

---

## 🎯 Fonctionnalités

### Pour l'Admin (Super User)

```
"Créer bailleur Natacha, 0660905072, natacha@email.com"
→ ✅ Bailleur créé + message auto envoyé

"Désactiver le bailleur ID 5"
→ ✅ Bailleur désactivé + notifié

"Supprimer définitivement le bailleur ID 3"
→ ✅ Supprimé + archivé + notifié

"Liste tous les bailleurs"
→ ✅ Liste complète avec stats
```

### Pour les Bailleurs

```
"Ajouter locataire Thomas, 0612345678, D5, 900€"
→ ✅ Locataire créé + message de bienvenue

"Qui n'a pas payé ?"
→ ✅ Liste des impayés

"Stats du mois"
→ ✅ Statistiques complètes
```

### Pour les Locataires

```
"J'ai payé mon loyer ?"
→ ✅ Vérification en temps réel

"C'est combien ?"
→ ✅ Info précise
```

---

## 🔧 Architecture Technique

### Agent IA Central

L'Agent IA (`app/core/agent.py`) :
- ✅ Analyse chaque message
- ✅ Décide quels tools appeler
- ✅ Orchestre les réponses
- ✅ Gère les conversations multi-tours

### System de Tools

Chaque tool (`app/tools/*`) :
- ✅ Une fonction = une action
- ✅ Enregistré dans `tools_registry.py`
- ✅ Appelé automatiquement par l'IA

### Système d'Événements

Chaque événement (`app/events/*`) :
- ✅ Déclenché automatiquement
- ✅ Actions en cascade
- ✅ Notifications multi-canaux

---

## 📱 Configuration WhatsApp

### 1. Compte Twilio

1. Créez un compte sur https://www.twilio.com/
2. Activez WhatsApp Sandbox
3. Notez vos credentials

### 2. Webhook

Pour le développement local :

```bash
# Terminal 1 : Lancez l'app
python start.py

# Terminal 2 : Lancez ngrok
ngrok http 8000
```

Puis configurez le webhook Twilio avec votre URL ngrok :
```
https://votre-url.ngrok-free.app/webhook/whatsapp
```

---

## 🎁 Bonus : Événements Automatiques

### Quand un bailleur est créé

```
Auto → Envoie WhatsApp de bienvenue
     → Envoie email de bienvenue
     → Notifie l'admin
```

### Quand un locataire est créé

```
Auto → Envoie WhatsApp au locataire
     → Envoie email avec infos
     → Notifie le bailleur
```

### Quand un paiement est reçu

```
Auto → Notifie le bailleur (WhatsApp)
     → Confirme au locataire (WhatsApp)
     → Envoie quittance (Email)
```

---

## 🔥 Ajouter une nouvelle API

Exemple : Ajouter l'envoi de SMS

### 1️⃣ Créer le service (15 lignes)

```python
# app/services/sms_service.py
class SMSService:
    def send_sms(self, to: str, message: str):
        # Logique Twilio SMS
        pass
```

### 2️⃣ Créer le tool (10 lignes)

```python
# app/tools/sms_tools.py
async def send_sms_tool(to: str, message: str):
    sms = SMSService()
    return sms.send_sms(to, message)
```

### 3️⃣ Enregistrer dans le registre (5 lignes)

```python
# app/core/tools_registry.py
"send_sms": {
    "function": send_sms_tool,
    "description": "Envoie un SMS",
    ...
}
```

**TERMINÉ !** L'IA peut maintenant envoyer des SMS ! 🎉

---

## 📊 Comparaison v1 vs v2

| Fonctionnalité | v1 | v2 |
|----------------|----|----|
| Agent IA autonome | ❌ | ✅ |
| Tool Calling | ❌ | ✅ |
| Admin bailleurs | ❌ | ✅ |
| Notifications auto | ❌ | ✅ |
| Système d'événements | ❌ | ✅ |
| Architecture modulaire | ❌ | ✅ |
| Ajouter une API | 2h | 15 min |

---

## 🆘 Dépannage

### Erreur de base de données

```bash
# Vérifiez PostgreSQL
psql -U postgres -d loyer_bot -c "SELECT 1;"

# Réinitialisez si besoin
python -c "from app.database import drop_db, init_db; drop_db(); init_db()"
```

### Erreur d'import

```bash
pip install -r requirements.txt --upgrade
```

### Le bot ne répond pas

1. Vérifiez que l'app tourne
2. Vérifiez que ngrok est lancé
3. Vérifiez le webhook Twilio
4. Regardez les logs du terminal

---

## 📖 Documentation Complète

Consultez les autres fichiers markdown :
- `ARCHITECTURE.md` - Diagrammes et explications
- `MIGRATION_GUIDE.md` - Migrer depuis la v1
- `FONCTIONNALITES_ADMIN.md` - Toutes les fonctions admin

---

## 🚀 Prêt à lancer !

```bash
python start.py
```

Bon développement ! 🎉
