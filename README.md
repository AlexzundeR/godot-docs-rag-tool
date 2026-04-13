# Godot Docs RAG Tool

Semantic search for Godot Engine documentation.

## Quick Start

### Docker (recommended)
```bash
cd godot-docs-rag-tool
docker-compose up -d
# Server: http://localhost:5001
```

### Local Python
```bash
pip install -r requirements.txt
python server.py
```

## API Endpoints

| Endpoint | Description |
|----------|------------|
| `/search?q=QUERY` | Semantic search |
| `/docs/PATH` | Static file serve |
| `/health` | Status |
| `/debug` | Debug info |

## MCP Integration

```bash
# Use in agent
curl "http://localhost:5001/search?q=signals+in+csharp"
```

## Tool Definition (for MCP)
```json
{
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
}
```

## Files
```
godot-docs-rag-tool/
├── server.py       # Main search server
├── mcp_server.py # MCP tool wrapper
├── Dockerfile
├── docker-compose.yml
├── data/docs/    # Godot docs (~300 HTML files)
├── indices/     # Pre-built FAISS index
└── requirements.txt
```

## Requirements
- Python 3.11+
- ~4GB RAM for embedding model
- ~500MB disk for index