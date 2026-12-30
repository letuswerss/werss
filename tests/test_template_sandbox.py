import unittest

from core.lax.template_parser import TemplateParser


class TemplateSandboxTests(unittest.TestCase):
    def test_dunder_traversal_is_rejected(self):
        result = TemplateParser("{{=().__class__.__base__.__subclasses__()}}").render({})

        self.assertTrue(result.startswith("[Error:"), result[:200])

    def test_import_call_is_rejected(self):
        result = TemplateParser("{{=__import__('os').system('true')}}").render({})

        self.assertTrue(result.startswith("[Error:"), result[:200])

    def test_attribute_method_call_is_rejected(self):
        result = TemplateParser("{{=user.__class__.__mro__}}").render({"user": {"name": "Alice"}})

        self.assertTrue(result.startswith("[Error:"), result[:200])

    def test_allowed_expression_features_keep_working(self):
        template = "{{= ', '.join(tags) if isinstance(tags, list) else str(tags) }}"
        result = TemplateParser(template).render({"tags": ["a", "b"]})

        self.assertEqual(result, "a, b")

    def test_defined_condition_keeps_working(self):
        template = "{% if feed is defined %}yes{% else %}no{% endif %}"
        self.assertEqual(TemplateParser(template).render({"feed": {}}), "yes")
        self.assertEqual(TemplateParser(template).render({}), "no")

    def test_custom_function_keeps_working(self):
        parser = TemplateParser("{{=add(1, 2)}}")
        parser.register_function("add", lambda a, b: a + b)

        self.assertEqual(parser.render({}), "3")


if __name__ == "__main__":
    unittest.main()
