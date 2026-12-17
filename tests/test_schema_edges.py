import unittest

from src.model_guard import SchemaNode, validate

SCHEMA = {
    'type': 'object',
    'required': ['score'],
    'properties': {
        'score': {'type': 'number', 'minimum': 0, 'maximum': 1},
        'tags': {'type': 'array', 'maxItems': 2, 'items': {'type': 'string'}},
    },
}

class EdgeCaseTests(unittest.TestCase):
    def setUp(self) -> None:
        self.node = SchemaNode.from_dict(SCHEMA)

    def test_number_bounds(self) -> None:
        errors = validate({'score': 1.5}, self.node)
        self.assertEqual(errors[0].path, '$.score')

    def test_array_max_items(self) -> None:
        errors = validate({'score': 0.5, 'tags': ['a', 'b', 'c']}, self.node)
        self.assertEqual(errors[0].path, '$.tags')

    def test_bad_item_type(self) -> None:
        errors = validate({'score': 0.5, 'tags': ['a', 3]}, self.node)
        self.assertEqual(errors[0].path, '$.tags[1]')

if __name__ == '__main__':
    unittest.main()
