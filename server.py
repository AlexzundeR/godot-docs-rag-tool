#!/usr/bin/env python3
"""
Godot Docs Search Server with MCP
Provides: /search, /docs/*, /health, /mcp/*
"""
import os
import json
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from index import SearchIndex

DOCS_PATH = os.environ.get("DOCS_PATH", "data/docs")
INDEX_PATH = os.environ.get("INDEX_PATH", "indices")
PORT = int(os.environ.get("PORT", "5001"))

app = Flask(__name__, static_folder=DOCS_PATH, static_url_path="/docs")
CORS(app)

search_index = SearchIndex(DOCS_PATH, INDEX_PATH)


def search(query: str, top_k: int = 5):
    return search_index.search(query, top_k)


@app.route("/health")
def health():
    return jsonify({
        "status": "ok",
        "chunks": search_index.count,
        "docs_path": DOCS_PATH
    })


@app.route("/search")
def search_api():
    query = request.args.get("q", "")
    top_k = int(request.args.get("k", 5))
    results = search(query, top_k)
    return jsonify({"query": query, "results": results})


@app.route("/index", methods=["POST"])
def index_docs():
    search_index.ensure()
    return jsonify({"status": "indexed", "chunks": search_index.count})


@app.route("/docs/<path:filename>")
def serve_docs(filename):
    return send_from_directory(DOCS_PATH, filename)


@app.route("/")
def index():
    return jsonify({
        "service": "godot-docs-search",
        "endpoints": [
            "/search?q=QUERY",
            "/docs/PATH",
            "/health",
            "/mcp (JSON-RPC)"
        ]
    })


@app.route("/debug")
def debug():
    return jsonify({
        "index_loaded": search_index.is_loaded,
        "chunks_count": search_index.count
    })


# MCP JSON-RPC endpoint
@app.route("/mcp", methods=["GET", "POST"])
def mcp_endpoint():
    """MCP JSON-RPC endpoint"""
    if request.method == "GET":
        return jsonify({
            "tools": [{
                "name": "search_godot_docs",
                "description": "Search Godot Engine documentation",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "top_k": {"type": "integer", "default": 3}
                    },
                    "required": ["query"]
                }
            }]
        })
    
    # POST - JSON-RPC
    data = request.json
    method = data.get("method")
    msg_id = data.get("id")
    params = data.get("params", {})
    
    response = {"jsonrpc": "2.0", "id": msg_id}
    
    if method == "initialize":
        response["result"] = {
            "protocolVersion": "2024-11-05",
            "serverInfo": {"name": "godot-docs", "version": "1.0"},
            "capabilities": {"tools": {}}
        }
    elif method == "tools/list":
        response["result"] = {
            "tools": [{
                "name": "search_godot_docs",
                "description": "Search Godot Engine documentation",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "top_k": {"type": "integer", "default": 3}
                    },
                    "required": ["query"]
                }
            }]
        }
    elif method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments", {})
        
        if tool_name != "search_godot_docs":
            response["error"] = {"code": -32601, "message": f"Unknown tool: {tool_name}"}
            return jsonify(response)
        
        query = arguments.get("query", "")
        top_k = arguments.get("top_k", 3)
        results = search(query, top_k)
        
        formatted = []
        for r in results:
            formatted.append({
                "title": r.get("title"),
                "content": r.get("content", "")[:500],
                "path": r.get("path"),
                "score": r.get("score")
            })
        
        response["result"] = {
            "content": [{"type": "text", "text": json.dumps(formatted, indent=2)}]
        }
    else:
        response["error"] = {"code": -32601, "message": f"Method not found: {method}"}
    
    return jsonify(response)


if __name__ == "__main__":
    search_index.ensure()
    print(f"Starting server at http://localhost:{PORT}")
    app.run(host="0.0.0.0", port=PORT)