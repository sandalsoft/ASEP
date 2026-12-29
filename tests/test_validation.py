import runpy
import unittest


class Validation(unittest.TestCase):
    def test_frontmatter(self):
        parse = runpy.run_path('scripts/validate-skills.py')['parse_simple_frontmatter']
        self.assertEqual(parse('name: demo')['name'], 'demo')
