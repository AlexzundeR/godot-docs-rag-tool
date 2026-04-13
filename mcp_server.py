#!/usr/bin/env python3
"""
MCP Server for Godot Docs Search
Provides MCP-compatible tool interface
"""
import json
import sys
sys.path.insert(0, ".")

import server as search_server

# MCP Tool Definition
TOOL_DEFINITION = {
    "name": "search_godot_docs",
    "description": "Search Godot Engine documentation. Use this when you need to find information about Godot API, tutorials, or best practices.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search query in natural language, e.g., 'how to use signals in csharp' or 'ui containers layout'"
            },
            "top_k": {
                "type": "integer",
                "description": "Number of results to return",
                "default": 3
            }
        },
        "required": ["query"]
    }
}


def handle_tool(tool_name: str, arguments: dict) -> dict:
    """Handle MCP tool call"""
    if tool_name == "search_godot_docs":
        query = arguments.get("query", "")
        top_k = arguments.get("top_k", 3)
        results = search_server.search(query, top_k)
        
        formatted = []
        for r in results:
            formatted.append({
                "title": r.get("title"),
                "content": r.get("content", "")[:500],
                "path": r.get("path"),
                "score": r.get("score")
            })
        
        return {"result": formatted}
    
    return {"error": f"Unknown tool: {tool_name}"}


if __name__ == "__main__":
    import server
    
    # Initialize search
    server.ensure_index()
    
    # Test tool
    result = handle_tool("search_godot_docs", {"query": "signals", "top_k": 2})
    print(json.dumps(result, indent=2))


import json

# CLI for testing
if __name__ == "__main__" and len(sys.argv) > 1:
    query = " ".join(sys.argv[1:])
    result = handle_tool("search_godot_docs", {"query": query})
    print(json.dumps(result, indent=2))