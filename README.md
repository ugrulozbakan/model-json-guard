# model-json-guard

Model JSONL often arrives with one bad row. This guard checks each response against a compact JSON schema and writes invalid rows to SQLite instead of failing the batch.

## Behavior
- Validates required keys, primitive types, enum values, string bounds, numeric bounds, and array item counts.
- Quarantines invalid rows in `quarantine.sqlite3` with source line, raw JSON, and error list.
- Exits `0` when every row is valid, `1` when rows were quarantined, and `2` on setup errors.
- `--limit` stops after N non-empty rows for fast sampling.
- Keeps the validator small enough to audit in one sitting.

## Usage
```sh
python -m src.model_guard responses.jsonl --schema out.schema.json
```
Sample output:
```json
{"checked": 12, "db": "quarantine.sqlite3", "invalid": 2, "valid": 10}
```
Inspect quarantined rows:
```sh
sqlite3 quarantine.sqlite3 "select source_line, errors from quarantine"
```

## Schema shape
```json
{
  "type": "object",
  "required": ["id", "choices"],
  "properties": {
    "id": {"type": "string", "minLength": 1},
    "choices": {"type": "array", "minItems": 1}
  }
}
```

## Caveats
- The validator covers the subset of JSON Schema used by model gateways, not the full spec.
- Records are stored as text; rotate or vacuum the SQLite file for long runs.
- Additional properties are allowed unless a future schema flag says otherwise.

## Tests
```sh
python -m unittest discover -s tests
```
