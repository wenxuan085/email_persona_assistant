#!/usr/bin/env python3
from flask import Flask, request, jsonify
import json
import uuid
from datetime import datetime

app = Flask(__name__)

# 内存存储，按命名空间隔离
memories = {}

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})

@app.route('/memory', methods=['POST'])
def store_memory():
    data = request.json
    memory_id = str(uuid.uuid4())
    
    # 获取命名空间
    namespace = data.get("namespace", "default")
    if namespace not in memories:
        memories[namespace] = []
    
    # 添加ID和时间戳
    data["id"] = memory_id
    if "timestamp" not in data:
        data["timestamp"] = datetime.now().isoformat()
    
    memories[namespace].append(data)
    return jsonify({"id": memory_id, "status": "stored"})

@app.route('/memory/query', methods=['POST'])
def query_memories():
    query = request.json
    namespace = query.get("namespace", "default")
    limit = query.get("limit", 10)
    
    if namespace not in memories:
        return jsonify({"memories": []})
    
    # 过滤记忆
    filtered = memories[namespace]
    
    # 应用查询条件
    if "email" in query:
        filtered = [m for m in filtered if m.get("email") == query["email"]]
    if "type" in query:
        filtered = [m for m in filtered if m.get("type") == query["type"]]
    if "text" in query:
        text = query["text"].lower()
        filtered = [m for m in filtered if text in json.dumps(m).lower()]
    
    # 限制数量
    filtered = filtered[:limit]
    return jsonify({"memories": filtered})

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='MCP Memory Server')
    parser.add_argument('--port', type=int, default=8000, help='Port to run server on')
    parser.add_argument('--host', type=str, default='0.0.0.0', help='Host to bind to')
    args = parser.parse_args()
    
    print(f"Starting MCP Memory Server on {args.host}:{args.port}")
    print(f"Health endpoint: http://{args.host}:{args.port}/health")
    print(f"Memory store endpoint: http://{args.host}:{args.port}/memory")
    print(f"Memory query endpoint: http://{args.host}:{args.port}/memory/query")
    print("Press Ctrl+C to stop the server")
    
    app.run(host=args.host, port=args.port, debug=True)