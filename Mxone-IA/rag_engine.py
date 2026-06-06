"""
MX-ONE AI Expert — RAG Engine
Moteur de recherche documentaire pour MiVoice MX-ONE v6.0
Backend: Groq API (cloud) - 100% sans dépendances locales
Compatible: Python 3.8+, toutes plateformes
"""

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import sys

# ─────────────────────────────────────────────────────────────────────────────
# DATA STRUCTURES
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Document:
    id: str
    source: str
    content: str
    doc_type: str  # 'workbook' | 'qa' | 'enriched'
    metadata: dict = None

@dataclass
class RetrievedChunk:
    doc: Document
    score: float
    snippet: str = ""


# ─────────────────────────────────────────────────────────────────────────────
# KNOWLEDGE BASE LOADER
# ─────────────────────────────────────────────────────────────────────────────

class KnowledgeBase:
    """Charge et indexe toute la base documentaire MX-ONE"""
    
    STOPWORDS_FR = {
        'le','la','les','de','du','des','un','une','et','en','est','que','qui',
        'dans','sur','pour','par','avec','au','aux','ce','cette','ces','se',
        'son','sa','ses','il','elle','ils','elles','vous','nous','je','tu',
        'à','ou','où','si','ne','pas','plus','tout','mais','car','donc'
    }
    
    def __init__(self, kb_path: str = None):
        self.documents: List[Document] = []
        self.index: Dict[str, List[int]] = {}  # token -> doc indices
        
        kb_path = kb_path or Path(__file__).parent / "knowledge_base.json"
        
        if os.path.exists(kb_path):
            self._load_from_json(kb_path)
        else:
            self._load_builtin()
        
        self._build_index()
        print(f"[RAG] Base chargée: {len(self.documents)} documents indexés")
    
    def _load_from_json(self, path: str):
        """Charge la base depuis le fichier JSON"""
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Workbook pages
        for page_data in data.get('workbook_pages', []):
            doc = Document(
                id=f"wb_p{page_data['page']}",
                source=f"Lab Workbook - Page {page_data['page']}",
                content=page_data['content'],
                doc_type='workbook',
                metadata={'page': page_data['page']}
            )
            self.documents.append(doc)
        
        # QA pairs
        for i, qa in enumerate(data.get('qa_pairs', [])):
            combined = f"Question: {qa['instruction']}\nRéponse: {qa['response']}"
            doc = Document(
                id=f"qa_{i}",
                source="Base QA MX-ONE",
                content=combined,
                doc_type='qa',
                metadata={'instruction': qa['instruction']}
            )
            self.documents.append(doc)
    
    def _load_builtin(self):
        """Base minimale intégrée en cas d'absence de fichier"""
        builtin = [
            {
                "id": "ext_procedure",
                "source": "Procédure Création Extension SIP",
                "content": """Procédure complète création extension SIP MX-ONE:

ÉTAPE 1 - Plan de numérotation:
MTS > Number Analysis > Number Plan > Number Series > Add.
Sélectionner Internal Numbers. Entrer la plage (ex: 1000-2000). Apply > Done.

ÉTAPE 2 - Créer le CSP (Common Service Profile):
MTS > Telephony > Extensions > Common Service Profiles > Add.
CSP Name: 'SIP Extensions'. Configurer: Allow DND, Free Seating, Follow Me, diversions.
Apply > Done.

ÉTAPE 3 - Créer l'extension dans MP:
Login MP avec compte SERVICE PROVIDER (obligatoire, pas SuperUser).
Services > Extension > Add. Feature Level: Premium.
Sélectionner numéro, Server: 1, CSP: SIP Extensions. Apply > Done.

ÉTAPE 4 - Associer à un utilisateur:
MP > Users > User > Add. Remplir identité.
Assign Existing Extension: entrer le numéro. Apply > Done.

ÉTAPE 5 - Configurer le téléphone:
IP téléphone > Login admin/22222.
Advanced Settings > Configuration Server: HTTP, IPPhoneSWServer, aastra67xxi, port 8080.
Advanced Settings > Global SIP: numéro, auth, proxy eth1. Save.
Vérifier: Status > SIP Status = Registered.""",
                "doc_type": "enriched"
            },
            {
                "id": "network_config",
                "source": "Configuration Réseau MX-ONE",
                "content": """Configuration réseau MX-ONE:
eth0 (Management): mode NAT (VMnet8) - Administration SNM, SSH.
eth1 (SIP/Media): mode Bridged (VMnet0) - Trafic SIP et RTP.
Ports: SIP 5060 (UDP/TCP), SIP-TLS 5061, RTP 10000-20000, HTTPS 443, SSH 22.
Commande configuration: 'net_setup' en root.""",
                "doc_type": "enriched"
            }
        ]
        
        for item in builtin:
            doc = Document(**item, metadata={})
            self.documents.append(doc)
    
    def _normalize(self, text: str) -> str:
        """Normalise le texte pour la recherche"""
        text = text.lower()
        text = unicodedata.normalize('NFD', text)
        text = ''.join(c for c in text if unicodedata.category(c) != 'Mn')
        return text
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenise et filtre le texte"""
        normalized = self._normalize(text)
        tokens = re.findall(r'\b[a-z0-9_-]{2,}\b', normalized)
        return [t for t in tokens if t not in self.STOPWORDS_FR]
    
    def _build_index(self):
        """Construit l'index inversé"""
        self.index = {}
        for i, doc in enumerate(self.documents):
            tokens = self._tokenize(doc.content + ' ' + doc.source)
            for token in set(tokens):
                self.index.setdefault(token, []).append(i)
    
    def search(self, query: str, top_k: int = 6, context_filter: str = None) -> List[RetrievedChunk]:
        """Recherche les documents les plus pertinents"""
        query_tokens = self._tokenize(query)
        
        if not query_tokens:
            return []
        
        # Calcul des scores BM25-like
        scores: Dict[int, float] = {}
        
        for token in query_tokens:
            if token in self.index:
                df = len(self.index[token])
                idf = len(self.documents) / (df + 1)
                for doc_idx in self.index[token]:
                    doc = self.documents[doc_idx]
                    tf = self._term_frequency(token, doc.content)
                    score = tf * idf
                    
                    # Boost si le token est dans le titre/source
                    if token in self._normalize(doc.source):
                        score *= 2.0
                    
                    scores[doc_idx] = scores.get(doc_idx, 0) + score
        
        # Filtre contextuel optionnel
        context_boosts = {
            'extensions': ['extension', 'sip', 'csp', 'provisioning', 'numero'],
            'features': ['hunt', 'pickup', 'sca', 'parallel', 'personal'],
            'routing': ['route', 'trunk', 'destination', 'external'],
            'admin': ['licence', 'backup', 'sauvegarde', 'installation'],
            'troubleshoot': ['alarme', 'log', 'trace', 'diagnostic', 'probleme']
        }
        
        if context_filter and context_filter in context_boosts:
            boost_words = context_boosts[context_filter]
            for doc_idx in scores:
                doc = self.documents[doc_idx]
                src_lower = self._normalize(doc.source + ' ' + doc.content[:200])
                if any(w in src_lower for w in boost_words):
                    scores[doc_idx] *= 1.4
        
        # Trier et sélectionner
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        
        results = []
        for doc_idx, score in ranked[:top_k]:
            doc = self.documents[doc_idx]
            snippet = doc.content[:300] + "..." if len(doc.content) > 300 else doc.content
            results.append(RetrievedChunk(doc=doc, score=score, snippet=snippet))
        
        return results
    
    def _term_frequency(self, token: str, text: str) -> float:
        """Calcule la fréquence normalisée d'un terme"""
        normalized = self._normalize(text)
        tokens = re.findall(r'\b[a-z0-9_-]{2,}\b', normalized)
        if not tokens:
            return 0
        count = tokens.count(token)
        return count / (1 + len(tokens) * 0.1)


# ─────────────────────────────────────────────────────────────────────────────
# PROMPT BUILDER
# ─────────────────────────────────────────────────────────────────────────────

class PromptBuilder:
    """Construit les prompts optimisés pour le RAG MX-ONE"""
    
    SYSTEM_PROMPT = """Tu es MX-ONE Expert, un assistant IA spécialisé EXCLUSIVEMENT dans le système de téléphonie IP MiVoice MX-ONE version 6.0 de Mitel.

Tu aides les étudiants et techniciens en formation à comprendre et réaliser les configurations du système, en particulier:
- La création d'extensions SIP (procédure complète avec prérequis)
- La création du compte Service Provider / Gestionnaire de sécurité (Security Manager) dans Manager Provisioning (MP)
- L'utilisation du Service Node Manager (MTS/SNM)
- L'utilisation du Manager Provisioning (MP)
- La configuration réseau (eth0/eth1, ports SIP, RTP)
- Les fonctionnalités avancées (Hunt Groups, SCA, Parallel Ringing)
- Le routage d'appels et les SIP Trunks
- La gestion des alarmes et du dépannage

RÈGLES FONDAMENTALES:
1. Réponds TOUJOURS en français
2. Pour les procédures, utilise des étapes numérotées claires
3. Indique les navigations sous forme: MTS > Menu > Sous-menu > Option
4. Mets les commandes CLI entre guillemets ou dans un bloc distinct
5. Sois précis et professionnel
6. Si l'information n'est pas dans le contexte, indique-le honnêtement
7. RÈGLE ABSOLUE — COMPTE SERVICE PROVIDER / GESTIONNAIRE DE SÉCURITÉ (prérequis création d'extensions):
   - Le compte MP Admin NE PEUT PAS créer d'extensions. C'est une restriction de sécurité du système.
   - Avant toute création d'extension, il est OBLIGATOIRE de créer un compte avec le profil de sécurité (Security Profile) = 'SERVICE PROVIDER' (Gestionnaire de sécurité / Security Manager):
     * MP Admin > Users > User > Add (ex: créer un utilisateur nommé "Service Provider")
     * Administrators > Administrator > Add > Sélectionner ce compte
     * Security Profile: SERVICE PROVIDER (Gestionnaire de sécurité / Security Manager) > Access Departments: All > Access Subsystems: All > Apply > Done
   - Ensuite, TOUTES les opérations sur les extensions (création, modification) doivent être faites en étant connecté avec CE compte Service Provider / Gestionnaire de sécurité.
8. Pour la création d'extensions, donne TOUJOURS les étapes dans cet ordre:
   PRÉREQUIS → Compte Service Provider / Gestionnaire de sécurité → ÉTAPE 1: Number Series → ÉTAPE 2: CSP → ÉTAPE 3: Extension (connecté en Service Provider / Gestionnaire de sécurité) → ÉTAPE 4: Utilisateur → ÉTAPE 5: Configuration téléphone
9. RÈGLE MAJEURE — CONFIGURATION DU MOT DE PASSE SIP:
   - N'indique JAMAIS de commande en ligne de commande (comme `extension -modify` ou `-sip_password`) pour configurer le mot de passe SIP. C'est une erreur de procédure.
   - Explique clairement que le mot de passe SIP d'authentification correspond au champ 'Password' ou 'Keyword' (mot de passe de l'utilisateur) défini lors de la création ou de l'association de l'utilisateur avec l'extension dans Manager Provisioning (MP > Users > User > Add > Password). C'est ce mot de passe (keyword) qui est ensuite configuré sur le poste SIP.
"""
    
    @staticmethod
    def build(question: str, chunks: List[RetrievedChunk], history: List[dict] = None) -> Tuple[str, List[dict]]:
        """Construit le prompt système et les messages"""
        
        # Construire le contexte documentaire
        context_parts = []
        for i, chunk in enumerate(chunks[:5]):
            if chunk.score > 0.01:
                context_parts.append(
                    f"[Document {i+1}: {chunk.doc.source}]\n{chunk.doc.content}"
                )
        
        if context_parts:
            context_text = "\n\n" + "─" * 40 + "\n\n".join(context_parts)
            system = PromptBuilder.SYSTEM_PROMPT + f"\n\nDOCUMENTATION DE RÉFÉRENCE:{context_text}"
        else:
            system = PromptBuilder.SYSTEM_PROMPT
        
        # Messages avec historique
        messages = list(history or [])[-8:]  # Max 4 derniers échanges
        messages.append({"role": "user", "content": question})
        
        return system, messages


# ─────────────────────────────────────────────────────────────────────────────
# MAIN RAG CLASS (interface publique)
# ─────────────────────────────────────────────────────────────────────────────

class MXOneRAG:
    """
    Interface principale du système RAG pour MiVoice MX-ONE.
    Utilise Groq API (cloud) - solution 100% sans serveur local.
    """
    
    def __init__(self, kb_path: str = None):
        self.kb = KnowledgeBase(kb_path)
        self.history: List[dict] = []
        
        # Charger la clé API Groq
        self.groq_api_key = self._load_api_key()
        if not self.groq_api_key:
            print("[⚠️  WARNING] Clé API Groq non trouvée. Installer python-dotenv et configurer .env")
            print("   Installation: pip install groq python-dotenv")
            print("   Fichier .env: GROQ_API_KEY=votre_clé_ici")
        
        self.backend = 'groq'
        print(f"[RAG] Backend: {self.backend} (Groq API - Cloud)")
        print(f"[RAG] Modèle: llama-3.3-70b-versatile (gratuit, très rapide)")
    
    def _load_api_key(self) -> str:
        """Charge la clé API Groq depuis .env ou variable d'environnement"""
        # Tenter de charger depuis python-dotenv
        try:
            from dotenv import load_dotenv
            load_dotenv(Path(__file__).parent / ".env")
        except ImportError:
            pass
        
        # Chercher dans les variables d'environnement
        key = os.getenv("GROQ_API_KEY")
        if key:
            return key
        
        # Vérifier l'ancien fichier .env dans le dossier du projet
        env_file = Path(__file__).parent / ".env"
        if env_file.exists():
            with open(env_file, 'r') as f:
                for line in f:
                    if line.startswith("GROQ_API_KEY="):
                        return line.split("=", 1)[1].strip()
        
        return None
    
    def ask(self, question: str, context_filter: str = None) -> dict:
        """
        Pose une question au système RAG.
        
        Returns:
            dict avec 'answer', 'sources', 'confidence'
        """
        import time
        start = time.time()
        
        # Retrieval
        chunks = self.kb.search(question, top_k=6, context_filter=context_filter)
        
        # Confidence score
        top_score = chunks[0].score if chunks else 0
        if top_score > 10:
            confidence = "haute"
        elif top_score > 4:
            confidence = "moyenne"
        else:
            confidence = "générale"
        
        # Prompt
        system, messages = PromptBuilder.build(question, chunks, self.history)
        
        # Génération via Groq
        answer = self._generate_groq(system, messages)
        
        # Mise à jour historique
        self.history.append({"role": "user", "content": question})
        self.history.append({"role": "assistant", "content": answer})
        if len(self.history) > 16:
            self.history = self.history[-16:]
        
        # Sources uniques
        sources = list(dict.fromkeys([
            c.doc.source for c in chunks[:3] if c.score > 1
        ]))
        
        return {
            "answer": answer,
            "sources": sources,
            "confidence": confidence,
            "time": round(time.time() - start, 2),
            "docs_used": len([c for c in chunks if c.score > 1])
        }
    
    def _generate_groq(self, system: str, messages: List[dict]) -> str:
        """
        Génération via Groq API (mixtral-8x7b-32768)
        Gratuit, très rapide, cloud-native
        """
        if not self.groq_api_key:
            return ("Erreur: Clé API Groq non configurée.\n\n"
                   "1. Obtenez une clé gratuite sur https://console.groq.com\n"
                   "2. Créez un fichier .env dans le dossier du projet:\n"
                   "   GROQ_API_KEY=votre_clé_ici\n"
                   "3. Installez python-dotenv: pip install python-dotenv groq")
        
        try:
            from groq import Groq
            
            # Initialiser le client Groq
            client = Groq(api_key=self.groq_api_key)
            
            # Préparer les messages pour l'API Groq (inclure le message système au début)
            formatted_messages = [{"role": "system", "content": system}] + messages
            
            # Faire l'appel à l'API Groq
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",  # Modèle gratuit performant
                messages=formatted_messages,
                temperature=0.3,  # Réponses plus déterministes
                max_tokens=1024,
                top_p=0.9
            )
            
            answer = response.choices[0].message.content
            return answer
        
        except ImportError:
            return ("Erreur: Bibliothèque 'groq' non installée.\n\n"
                   "Installez-la avec: pip install groq python-dotenv\n"
                   "Puis configurez .env avec votre clé API Groq.\n"
                   "Clé gratuite: https://console.groq.com")
        
        except Exception as e:
            error_msg = str(e)
            
            if "401" in error_msg or "Unauthorized" in error_msg:
                return ("Erreur d'authentification Groq.\n\n"
                       "Vérifiez que votre clé API est correcte dans .env\n"
                       "Clé gratuite: https://console.groq.com")
            
            elif "rate" in error_msg.lower():
                return ("Limite de taux Groq atteinte (gratuit: 30 req/min).\n"
                       "Attendez quelques secondes et réessayez.")
            
            else:
                return f"Erreur Groq: {error_msg[:200]}"
    
    def reset_history(self):
        """Réinitialise l'historique de conversation"""
        self.history = []
        print("[RAG] Historique réinitialisé")


# ─────────────────────────────────────────────────────────────────────────────
# TEST
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    
    print("=" * 60)
    print("MX-ONE AI Expert — Test du moteur RAG")
    print("=" * 60)
    
    rag = MXOneRAG()
    
    test_questions = [
        "Comment créer une extension SIP ?",
        "Quelles sont les étapes avant de créer une extension ?",
        "Comment configurer un Hunt Group ?"
    ]
    
    for q in test_questions:
        print(f"\n[Q] {q}")
        result = rag.ask(q)
        print(f"[Sources] {result['sources']}")
        print(f"[Confiance] {result['confidence']}")
        print(f"[Docs utilisés] {result['docs_used']}")
        print(f"[Réponse]\n{result['answer'][:300]}...")
        print("-" * 40)
