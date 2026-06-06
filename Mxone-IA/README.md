# 🔧 MX-ONE AI Expert
### Assistant IA Spécialisé — MiVoice MX-ONE v6.0

Un assistant IA local, performant et précis, dédié à la configuration du système de téléphonie IP MiVoice MX-ONE version 6.0. Conçu pour les étudiants et techniciens en formation.

---

## 📋 Ce que l'IA sait faire

- ✅ Créer des extensions SIP (procédure complète en 5 étapes)
- ✅ Configurer le plan de numérotation (Number Series)
- ✅ Créer des profils CSP (Common Service Profile)
- ✅ Utiliser le Manager Provisioning (MP)
- ✅ Configurer les téléphones Mitel 6700i/6800i
- ✅ Créer Hunt Groups, SCA, Parallel Ringing
- ✅ Configurer des SIP Trunks
- ✅ Gérer les alarmes et diagnostics
- ✅ Procédures de sauvegarde et redondance
- ✅ Toutes les procédures des Labs (Modules 2 à 11)

---

## 🖥 Configuration matérielle recommandée
- **CPU:** Intel Core i3 (minimum) ✅ votre config
- **RAM:** 16 GB ✅ votre config  
- **SSD:** 512 GB ✅ votre config
- **OS:** Windows 10/11, Linux, ou macOS

---

## 🚀 Installation Rapide (Recommandée)

### Option A — Interface Web Standalone (SANS serveur)
Ouvrez simplement `mxone-assistant.html` dans votre navigateur Chrome/Firefox.  
L'IA utilise l'API Anthropic via Claude Sonnet.  
**Aucune installation Python requise.**

### Option B — Serveur Local avec Ollama (RECOMMANDÉE pour performances)

```bash
# 1. Installer Ollama (LLM local rapide)
# Windows: https://ollama.ai/download
# Linux: curl -fsSL https://ollama.com/install.sh | sh

# 2. Télécharger le modèle phi3 (~2.3GB, optimisé CPU)
ollama pull phi3

# 3. Cloner/copier ce projet
cd mxone-ai

# 4. Installer les dépendances Python
pip install flask flask-cors requests

# 5. Lancer le serveur
python app.py

# 6. Ouvrir dans le navigateur
# → http://localhost:5000
```

### Option C — Avec Fine-tuning complet

```bash
# 1. Installer toutes les dépendances
pip install -r requirements.txt --index-url https://download.pytorch.org/whl/cpu

# 2. Lancer le fine-tuning (environ 15-30 min sur i3)
python train.py

# 3. Lancer l'application
python app.py
```

---

## 📁 Structure du Projet

```
mxone-ai/
│
├── mxone-assistant.html  ← Interface web standalone (ouvrir directement)
├── app.py                ← Serveur Flask
├── rag_engine.py         ← Moteur RAG avec indexation documentaire
├── train.py              ← Fine-tuning LoRA (optionnel)
├── knowledge_base.json   ← Base documentaire (54 pages + 100 QA)
├── requirements.txt      ← Dépendances Python
└── README.md             ← Ce fichier
```

---

## 🔌 API REST (pour intégrations)

### POST /ask
```json
// Requête
{
  "question": "Comment créer une extension SIP ?",
  "context_filter": "extensions",   // optionnel: all/extensions/features/routing/admin/troubleshoot
  "reset_history": false             // optionnel: réinitialiser la conversation
}

// Réponse
{
  "response": "Procédure complète en 5 étapes...",
  "sources": ["Module 6 - Extensions", "Base QA MX-ONE"],
  "confidence": "haute",
  "time": 1.23,
  "docs_used": 4
}
```

### GET /health
```json
{
  "status": "ok",
  "docs": 152,
  "backend": "ollama",
  "version": "MX-ONE AI v1.0"
}
```

---

## 🤖 Modèles LLM Supportés

| Modèle | RAM | Vitesse | Qualité | Recommandé |
|--------|-----|---------|---------|------------|
| **phi3** (via Ollama) | ~2.5GB | ⚡⚡⚡ | ⭐⭐⭐⭐ | ✅ OUI |
| phi3:medium | ~7.9GB | ⚡⚡ | ⭐⭐⭐⭐⭐ | Optionnel |
| distilgpt2 (fine-tuné) | ~400MB | ⚡⚡⚡⚡ | ⭐⭐⭐ | Fallback |
| Claude Sonnet (API) | N/A | ⚡⚡⚡ | ⭐⭐⭐⭐⭐ | Interface web |

---

## 🎓 Procédure Clé — Création d'Extension SIP

L'IA vous guidera à travers ces 5 étapes:

1. **Étape 1** — Créer la série de numéros (Number Series)
2. **Étape 2** — Créer le profil CSP (Common Service Profile)
3. **Étape 3** — Créer l'extension dans Manager Provisioning
4. **Étape 4** — Associer l'extension à un utilisateur
5. **Étape 5** — Configurer le téléphone physique

---

## 🔧 Dépannage

| Problème | Solution |
|---------|----------|
| `Ollama not found` | Installer Ollama ou utiliser l'interface HTML standalone |
| `Port 5000 occupé` | Modifier le port dans `app.py` |
| Réponses lentes | Utiliser Ollama avec phi3 (plus rapide que transformers) |
| `ModuleNotFoundError` | `pip install flask flask-cors` |

---

## 📊 Base Documentaire

- **54 pages** du Lab Workbook officiel (T-MXONE-6.0-C-IM-LL)
- **100 paires QA** spécialisées MX-ONE
- **Indexation BM25** pour retrieval rapide
- **Boost contextuel** selon le module sélectionné

---

*Développé pour la formation MiVoice MX-ONE Core Installation and Maintenance*  
*Version: 1.0 | Modèle: Claude Sonnet 4 | Base: MX-ONE v6.0*
