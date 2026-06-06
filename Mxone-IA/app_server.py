"""
MX-ONE AI Expert — Application Flask
Serveur web pour l'assistant IA MiVoice MX-ONE v6.0
"""

from flask import Flask, request, jsonify, render_template_string, send_file
from flask_cors import CORS
import time
import os
import json
import sys
from pathlib import Path

# Ajouter le dossier au path
sys.path.insert(0, str(Path(__file__).parent))

app = Flask(__name__)
CORS(app)

# Chargement lazy du RAG (évite le chargement au démarrage)
_rag = None

def get_rag():
    global _rag
    if _rag is None:
        from rag_engine import MXOneRAG
        kb_path = Path(__file__).parent / "knowledge_base.json"
        _rag = MXOneRAG(str(kb_path))
    return _rag


# ─────────────────────────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    """Servir l'interface HTML"""
    html_path = Path(__file__).parent / "index.html"
    if html_path.exists():
        with open(html_path, 'r', encoding='utf-8') as f:
            return f.read()
    return "Interface non trouvée. Copiez index.html dans le dossier.", 404


@app.route("/ask", methods=["POST"])
def ask_api():
    """
    Endpoint principal pour les questions.
    
    Body JSON:
        question (str): La question de l'utilisateur
        context_filter (str, optional): Filtre contextuel ('extensions', 'features', etc.)
        reset_history (bool, optional): Réinitialiser l'historique
    
    Returns:
        response (str): Réponse de l'IA
        sources (list): Sources documentaires utilisées
        confidence (str): Niveau de confiance
        time (float): Temps de traitement en secondes
        docs_used (int): Nombre de documents utilisés
    """
    try:
        data = request.json
        if not data:
            return jsonify({"error": "Corps JSON requis"}), 400
        
        question = data.get("question", "").strip()
        if not question:
            return jsonify({"error": "Question vide"}), 400
        
        context_filter = data.get("context_filter")
        
        if data.get("reset_history"):
            get_rag().reset_history()
        
        # Appel RAG
        start = time.time()
        rag = get_rag()
        result = rag.ask(question, context_filter=context_filter)
        
        return jsonify({
            "response": result["answer"],
            "sources": result["sources"],
            "confidence": result["confidence"],
            "time": result["time"],
            "docs_used": result["docs_used"]
        })
    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({
            "error": str(e),
            "response": f"Erreur interne: {str(e)}"
        }), 500


@app.route("/health", methods=["GET"])
def health():
    """Vérification santé du service"""
    try:
        rag = get_rag()
        return jsonify({
            "status": "ok",
            "docs": len(rag.kb.documents),
            "backend": rag.backend,
            "version": "MX-ONE AI v1.0"
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/reset", methods=["POST"])
def reset():
    """Réinitialise la conversation"""
    try:
        get_rag().reset_history()
        return jsonify({"status": "ok", "message": "Conversation réinitialisée"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/search", methods=["POST"])
def search():
    """Recherche dans la base documentaire (sans génération)"""
    try:
        data = request.json
        query = data.get("query", "")
        top_k = int(data.get("top_k", 5))
        
        rag = get_rag()
        chunks = rag.kb.search(query, top_k=top_k)
        
        return jsonify({
            "results": [
                {
                    "source": c.doc.source,
                    "score": round(c.score, 3),
                    "snippet": c.doc.content[:400],
                    "type": c.doc.doc_type
                }
                for c in chunks if c.score > 0
            ]
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 70)
    print("  [Start] MX-ONE AI Expert - Demarrage (Groq Cloud)")
    print("=" * 70)
    print("  Interface:  http://localhost:5000")
    print("  API /ask:   http://localhost:5000/ask (POST)")
    print("  API Health: http://localhost:5000/health (GET)")
    print("  Search:     http://localhost:5000/search (POST)")
    print("  Reset:      http://localhost:5000/reset (POST)")
    print("=" * 70)
    print("  Backend: Groq API (llama-3.3-70b-versatile)")
    print("  Config: Verifiez le fichier .env pour GROQ_API_KEY")
    print("=" * 70)
    
    # Pré-charger le RAG
    print("\n[Init] Chargement de la base documentaire...")
    rag = get_rag()
    print(f"[Init] OK: {len(rag.kb.documents)} documents indexes")
    print("[Init] Pret!")
    
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False,
        threaded=True
    )
