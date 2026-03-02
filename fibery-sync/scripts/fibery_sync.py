#!/usr/bin/env python3
"""
Fibery API helper for PRD-to-Fibery sync.
All functions use stdlib only (urllib.request) — no external dependencies.

Usage from Claude skill:
    python3 fibery_sync.py <command> [args...]

Commands:
    discover         <workspace> <token>
    create_entity    <workspace> <token> <type> <entity_json>
    create_batch     <workspace> <token> <type> <entities_json>
    query            <workspace> <token> <query_json>
    get_secrets      <workspace> <token> <type> <entity_names_json>
    update_doc       <workspace> <token> <secret> <content>
    create_type      <workspace> <token> <type_name> <fields_json>
"""

import json
import sys
import urllib.request
import urllib.error


def _api_call(workspace, token, commands):
    """Execute Fibery API commands and return parsed results."""
    url = f"https://{workspace}/api/commands"
    payload = json.dumps(commands).encode()
    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Authorization", f"Token {token}")
    req.add_header("Content-Type", "application/json")
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode() if e.fp else ""
        return [{"success": False, "result": {"message": f"HTTP {e.code}: {body}"}}]
    except Exception as e:
        return [{"success": False, "result": {"message": str(e)}}]


def _doc_call(workspace, token, secret, content):
    """Update a Fibery rich text document."""
    url = f"https://{workspace}/api/documents/{secret}"
    payload = json.dumps({"content": content}).encode()
    req = urllib.request.Request(url, data=payload, method="PUT")
    req.add_header("Authorization", f"Token {token}")
    req.add_header("Content-Type", "application/json")
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        result = resp.read().decode()
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "result": str(e)}


def discover_schema(workspace, token):
    """Discover workspace schema: domain types, their fields, workflow states, and enum values."""
    data = _api_call(workspace, token, [{"command": "fibery.schema/query", "args": {}}])
    if not data[0].get("success"):
        print(json.dumps({"error": data[0].get("result", "Schema query failed")}))
        return

    types = data[0]["result"]["fibery/types"]
    result = {"types": {}, "enums": []}

    for t in types:
        if not t.get("fibery/meta", {}).get("fibery/domain?", False):
            continue
        if t.get("fibery/deleted?", False):
            continue

        name = t["fibery/name"]
        fields = []
        enum_types = []

        for f in t.get("fibery/fields", []):
            if f.get("fibery/deleted?", False):
                continue
            field_info = {
                "name": f["fibery/name"],
                "type": f["fibery/type"],
            }
            meta = f.get("fibery/meta", {})
            if meta.get("fibery/relation"):
                field_info["relation"] = True
            if meta.get("fibery/collection?"):
                field_info["collection"] = True
            if meta.get("ui/title?"):
                field_info["title"] = True
            fields.append(field_info)

            # Track enum/workflow types to query
            ftype = f["fibery/type"]
            if ftype.startswith("workflow/state_") or (
                "/" in ftype and not ftype.startswith("fibery/") and not ftype.startswith("Collaboration")
                and not ftype.startswith("comments/") and not ftype.startswith("avatar/")
                and ftype != name and "~" not in ftype
            ):
                enum_types.append(ftype)

        result["types"][name] = {"fields": fields, "enums": enum_types}

    # Query all enum types for their values
    enum_queries = []
    all_enum_types = set()
    for tinfo in result["types"].values():
        for et in tinfo["enums"]:
            if et not in all_enum_types:
                all_enum_types.add(et)
                enum_queries.append({
                    "command": "fibery.entity/query",
                    "args": {"query": {
                        "q/from": et,
                        "q/select": ["fibery/id", "enum/name"],
                        "q/limit": 50
                    }}
                })

    if enum_queries:
        enum_data = _api_call(workspace, token, enum_queries)
        enum_types_list = list(all_enum_types)
        for i, ed in enumerate(enum_data):
            if ed.get("success"):
                result["enums"].append({
                    "type": enum_types_list[i],
                    "values": ed["result"]
                })

    print(json.dumps(result, indent=2))


def create_entity(workspace, token, entity_type, entity_fields):
    """Create a single entity. entity_fields is a dict of field_name: value."""
    cmd = {
        "command": "fibery.entity/create",
        "args": {"type": entity_type, "entity": entity_fields}
    }
    data = _api_call(workspace, token, [cmd])
    print(json.dumps(data[0], indent=2))


def create_batch(workspace, token, entity_type, entities):
    """Create multiple entities of the same type. entities is a list of field dicts."""
    commands = [
        {"command": "fibery.entity/create", "args": {"type": entity_type, "entity": e}}
        for e in entities
    ]
    data = _api_call(workspace, token, commands)
    results = []
    for d in data:
        if d.get("success"):
            results.append({"success": True, "id": d["result"].get("fibery/id"), "name": next(
                (v for k, v in d["result"].items() if k.endswith("/Name") or k.endswith("/name")), None
            )})
        else:
            results.append({"success": False, "error": d.get("result", {}).get("message", "Unknown error")})
    print(json.dumps(results, indent=2))


def query(workspace, token, query_obj):
    """Execute a Fibery entity query."""
    cmd = {"command": "fibery.entity/query", "args": {"query": query_obj}}
    data = _api_call(workspace, token, [cmd])
    print(json.dumps(data[0], indent=2))


def get_secrets(workspace, token, entity_type, entity_names):
    """Get document secrets for entities by name, for updating rich text fields."""
    # First find the Description field name
    schema = _api_call(workspace, token, [{"command": "fibery.schema/query", "args": {}}])
    desc_field = None
    title_field = None
    if schema[0].get("success"):
        for t in schema[0]["result"]["fibery/types"]:
            if t["fibery/name"] == entity_type:
                for f in t.get("fibery/fields", []):
                    if f["fibery/type"] == "Collaboration~Documents/Document" and not f.get("fibery/deleted?"):
                        desc_field = f["fibery/name"]
                    if f.get("fibery/meta", {}).get("ui/title?"):
                        title_field = f["fibery/name"]
                break

    if not desc_field or not title_field:
        print(json.dumps({"error": f"Could not find description or title field for {entity_type}"}))
        return

    # Query entities and their document secrets
    results = []
    for name in entity_names:
        q = {
            "command": "fibery.entity/query",
            "args": {
                "query": {
                    "q/from": entity_type,
                    "q/select": ["fibery/id", title_field, {desc_field: ["Collaboration~Documents/secret"]}],
                    "q/where": ["=", [title_field], "$name"],
                    "q/limit": 1
                },
                "params": {"$name": name}
            }
        }
        data = _api_call(workspace, token, [q])
        if data[0].get("success") and data[0]["result"]:
            entity = data[0]["result"][0]
            secret = entity.get(desc_field, {}).get("Collaboration~Documents/secret")
            results.append({"name": name, "secret": secret, "id": entity.get("fibery/id")})
        else:
            results.append({"name": name, "secret": None, "error": "Not found"})

    print(json.dumps(results, indent=2))


def update_doc(workspace, token, secret, content):
    """Update a rich text document by its secret."""
    result = _doc_call(workspace, token, secret, content)
    print(json.dumps(result))


def create_type(workspace, token, type_name, custom_fields):
    """Create a new entity type with required system fields plus custom fields.
    custom_fields is a list of {name, type, meta?} dicts.
    """
    system_fields = [
        {"fibery/name": "fibery/id", "fibery/type": "fibery/uuid",
         "fibery/meta": {"fibery/id?": True, "fibery/readonly?": True, "fibery/secured?": False}},
        {"fibery/name": "fibery/public-id", "fibery/type": "fibery/text",
         "fibery/meta": {"fibery/public-id?": True, "fibery/readonly?": True, "fibery/secured?": False}},
        {"fibery/name": "fibery/creation-date", "fibery/type": "fibery/date-time",
         "fibery/meta": {"fibery/creation-date?": True, "fibery/readonly?": True,
                         "fibery/default-value": "$now", "fibery/secured?": False}},
        {"fibery/name": "fibery/modification-date", "fibery/type": "fibery/date-time",
         "fibery/meta": {"fibery/modification-date?": True, "fibery/readonly?": True,
                         "fibery/default-value": "$now", "fibery/secured?": False, "fibery/required?": True}},
        {"fibery/name": "fibery/created-by", "fibery/type": "fibery/user",
         "fibery/meta": {"fibery/readonly?": True, "fibery/default-value": {"fibery/id": "$my-id"}}},
        {"fibery/name": "fibery/rank", "fibery/type": "fibery/rank"},
    ]

    all_fields = system_fields[:]
    for cf in custom_fields:
        field = {"fibery/name": cf["name"], "fibery/type": cf["type"]}
        if "meta" in cf:
            field["fibery/meta"] = cf["meta"]
        # Add entity-component meta for Document fields
        if cf["type"] == "Collaboration~Documents/Document":
            field.setdefault("fibery/meta", {})
            field["fibery/meta"].update({
                "fibery/entity-component?": True,
                "fibery/required?": True,
                "fibery/readonly?": False,
                "ui/hidden?": False,
            })
        all_fields.append(field)

    cmd = [{
        "command": "fibery.schema/batch",
        "args": {"commands": [{
            "command": "schema.type/create",
            "args": {
                "fibery/name": type_name,
                "fibery/meta": {"fibery/domain?": True, "fibery/secured?": True},
                "fibery/fields": all_fields
            }
        }]}
    }]
    data = _api_call(workspace, token, cmd)
    print(json.dumps(data[0], indent=2))


# CLI interface
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: fibery_sync.py <command> [args...]")
        print("Commands: discover, create_entity, create_batch, query, get_secrets, update_doc, create_type")
        sys.exit(1)

    command = sys.argv[1]

    if command == "discover":
        discover_schema(sys.argv[2], sys.argv[3])
    elif command == "create_entity":
        create_entity(sys.argv[2], sys.argv[3], sys.argv[4], json.loads(sys.argv[5]))
    elif command == "create_batch":
        create_batch(sys.argv[2], sys.argv[3], sys.argv[4], json.loads(sys.argv[5]))
    elif command == "query":
        query(sys.argv[2], sys.argv[3], json.loads(sys.argv[4]))
    elif command == "get_secrets":
        get_secrets(sys.argv[2], sys.argv[3], sys.argv[4], json.loads(sys.argv[5]))
    elif command == "update_doc":
        update_doc(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
    elif command == "create_type":
        create_type(sys.argv[2], sys.argv[3], sys.argv[4], json.loads(sys.argv[5]))
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)
