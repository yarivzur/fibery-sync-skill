# Fibery API Reference

## Authentication

All requests require:
```
Authorization: Token <api_token>
Content-Type: application/json
```

API tokens are generated in Fibery → Settings → API Tokens.

## Base URLs

- Commands API: `https://<workspace>.fibery.io/api/commands`
- Documents API: `https://<workspace>.fibery.io/api/documents/<secret>`

## Commands API

All commands are sent as POST to `/api/commands` with a JSON array of command objects.
Multiple commands can be batched in a single request.

### Entity Commands

#### Create Entity
```json
{
  "command": "fibery.entity/create",
  "args": {
    "type": "Space/TypeName",
    "entity": {
      "Space/Name": "Entity name",
      "Space/FieldName": "value",
      "workflow/state": {"fibery/id": "state-uuid"},
      "Space/RelatedEntity": {"fibery/id": "related-uuid"}
    }
  }
}
```

Returns: `{"success": true, "result": {"fibery/id": "uuid", ...all fields...}}`

#### Query Entities
```json
{
  "command": "fibery.entity/query",
  "args": {
    "query": {
      "q/from": "Space/TypeName",
      "q/select": ["Field1", "Field2", {"RelationField": ["SubField1"]}],
      "q/where": ["=", ["FieldName"], "$param"],
      "q/limit": 10
    },
    "params": {"$param": "value"}
  }
}
```

**Where clause operators**: `=`, `!=`, `>`, `<`, `>=`, `<=`, `in`, `and`, `or`, `not`

**Nested selects** for relations:
```json
{"Space/Tasks": {"q/select": ["Space/Name"], "q/limit": 50}}
```

### Schema Commands

#### Query Schema
```json
{"command": "fibery.schema/query", "args": {}}
```

Returns all types with their fields. Filter for domain types using:
- `fibery/meta.fibery/domain?` = true (user-created types)
- `fibery/deleted?` = false

Key field metadata:
- `ui/title?`: true = this is the title/name field
- `fibery/relation`: present = this is a relation field
- `fibery/collection?`: true = one-to-many relation
- `fibery/entity-component?`: true = embedded entity (like Document)

#### Create New Type
```json
{
  "command": "fibery.schema/batch",
  "args": {
    "commands": [{
      "command": "schema.type/create",
      "args": {
        "fibery/name": "Space/NewType",
        "fibery/meta": {"fibery/domain?": true, "fibery/secured?": true},
        "fibery/fields": [
          // REQUIRED system fields:
          {"fibery/name": "fibery/id", "fibery/type": "fibery/uuid", "fibery/meta": {"fibery/id?": true, "fibery/readonly?": true, "fibery/secured?": false}},
          {"fibery/name": "fibery/public-id", "fibery/type": "fibery/text", "fibery/meta": {"fibery/public-id?": true, "fibery/readonly?": true, "fibery/secured?": false}},
          {"fibery/name": "fibery/creation-date", "fibery/type": "fibery/date-time", "fibery/meta": {"fibery/creation-date?": true, "fibery/readonly?": true, "fibery/default-value": "$now", "fibery/secured?": false}},
          {"fibery/name": "fibery/modification-date", "fibery/type": "fibery/date-time", "fibery/meta": {"fibery/modification-date?": true, "fibery/readonly?": true, "fibery/default-value": "$now", "fibery/secured?": false, "fibery/required?": true}},
          {"fibery/name": "fibery/created-by", "fibery/type": "fibery/user", "fibery/meta": {"fibery/readonly?": true, "fibery/default-value": {"fibery/id": "$my-id"}}},
          {"fibery/name": "fibery/rank", "fibery/type": "fibery/rank"},
          // Custom fields:
          {"fibery/name": "Space/Name", "fibery/type": "fibery/text", "fibery/meta": {"ui/title?": true}},
          {"fibery/name": "Space/Description", "fibery/type": "Collaboration~Documents/Document", "fibery/meta": {"fibery/entity-component?": true, "fibery/required?": true, "fibery/readonly?": false, "ui/hidden?": false}}
        ]
      }
    }]
  }
}
```

**Critical**: Document fields MUST include `"fibery/entity-component?": true` and `"fibery/required?": true` in their meta, or creation will fail.

## Documents API (Rich Text)

Rich text fields in Fibery are stored as separate documents. To update them:

### Step 1: Get the document secret
Query the entity and select the Description field's secret:
```json
{
  "q/from": "Space/Type",
  "q/select": [{"Space/Description": ["Collaboration~Documents/secret"]}],
  "q/where": ["=", ["fibery/id"], "$id"]
}
```

### Step 2: Update the document
```
PUT https://<workspace>.fibery.io/api/documents/<secret>
Content-Type: application/json
Authorization: Token <token>

{"content": "# Markdown content here\n\n- [ ] Checklist item\n- [ ] Another item"}
```

Returns `true` on success.

**Content format**: Markdown. Supports headers, lists, bold, italic, links, and checkboxes (`- [ ]`).

## Common Patterns

### Setting workflow state on create
```json
"workflow/state": {"fibery/id": "state-uuid-from-enum-query"}
```

### Setting enum fields (like Priority)
```json
"Space/Priority": {"fibery/id": "priority-uuid-from-enum-query"}
```

### Setting a relation (parent entity)
```json
"Space/Feature": {"fibery/id": "parent-feature-uuid"}
```

### Querying enum values
```json
{"q/from": "workflow/state_Space/TypeName", "q/select": ["fibery/id", "enum/name"]}
```

## Known Gotchas

1. **Rich text can't be set on create** — must create entity first, get document secret, then PUT to documents API
2. **Shell escaping** — use Python `urllib.request` instead of curl for complex payloads
3. **Relations via schema API** — creating relation fields between types via API is unreliable; easier to add in Fibery UI
4. **Namespace matters** — custom fields from gallery apps use `user/` prefix, not the app name
5. **Debounce rapid creates** — creating many entities in quick succession works fine via batch commands in a single request
