import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.model_guard import SchemaNode, main, run, validate

SCHEMA = {
    'type': 'object',
    'required': ['id', 'choices'],
    'properties': {
        'id': {'type': 'string', 'minLength': 2},
        'model': {'type': 'string', 'enum': ['gpt-4o-mini', 'llama3.1']},
        'choices': {'type': 'array', 'minItems': 1, 'items': {'type': 'object'}},
        'usage': {'type': 'object'},
    },
}

class ValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.node = SchemaNode.from_dict(SCHEMA)

    def test_valid_record(self) -> None:
        record = {'id': 'abc', 'model': 'gpt-4o-mini', 'choices': [{'text': 'ok'}]}
        self.assertEqual(validate(record, self.node), [])

    def test_missing_required(self) -> None:
        errors = validate({'id': 'abc'}, self.node)
        self.assertEqual([error.path for error in errors], ['$.choices'])

    def test_enum_and_bounds(self) -> None:
        record = {'id': 'a', 'model': 'other', 'choices': []}
        errors = validate(record, self.node)
        paths = {error.path for error in errors}
        self.assertIn('$.id', paths)
        self.assertIn('$.model', paths)
        self.assertIn('$.choices', paths)

    def test_array_items(self) -> None:
        record = {'id': 'abc', 'choices': ['not-object']}
        errors = validate(record, self.node)
        self.assertEqual(errors[0].path, '$.choices[0]')

class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.schema = self.root / 'schema.json'
        self.schema.write_text(json.dumps(SCHEMA), encoding='utf-8')
        self.responses = self.root / 'responses.jsonl'
        rows = [
            {'id': 'ok1', 'model': 'gpt-4o-mini', 'choices': [{'text': 'fine'}]},
            {'id': 'x', 'model': 'other', 'choices': []},
            {'id': 'ok2', 'model': 'llama3.1', 'choices': [{'text': 'fine'}]},
        ]
        self.responses.write_text('\n'.join(json.dumps(row) for row in rows) + '\n', encoding='utf-8')
        self.db = self.root / 'quarantine.sqlite3'

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_run_quarantines_invalid_rows(self) -> None:
        summary = run(self.responses, self.schema, self.db)
        self.assertEqual(summary['checked'], 3)
        self.assertEqual(summary['valid'], 2)
        self.assertEqual(summary['invalid'], 1)
        with sqlite3.connect(self.db) as conn:
            count = conn.execute('select count(*) from quarantine').fetchone()[0]
            source_line = conn.execute('select source_line from quarantine').fetchone()[0]
        self.assertEqual(count, 1)
        self.assertEqual(source_line, 2)

    def test_main_exit_codes(self) -> None:
        self.assertEqual(main([str(self.responses), '--schema', str(self.schema), '--db', str(self.db)]), 1)
        clean = self.root / 'clean.jsonl'
        clean.write_text(json.dumps({'id': 'ok1', 'model': 'gpt-4o-mini', 'choices': [{}]}) + '\n', encoding='utf-8')
        self.assertEqual(main([str(clean), '--schema', str(self.schema), '--db', str(self.root / 'clean.sqlite3')]), 0)

    def test_limit(self) -> None:
        summary = run(self.responses, self.schema, self.db, limit=1)
        self.assertEqual(summary['checked'], 1)
        self.assertEqual(summary['invalid'], 0)

if __name__ == '__main__':
    unittest.main()
