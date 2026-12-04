"""The icon tag: inline SVG from the site's own files."""
from django.template import Context, Template
from django.test import SimpleTestCase


def render(text, **context):
    """Render template text that loads the icon tag."""
    template = Template('{% load otahque_icons %}' + text)
    return template.render(Context(context))


class IconTagTests(SimpleTestCase):
    """{% icon %} reads only files in otahque/icons/."""

    def test_an_icon_is_inline_and_hidden(self):
        html = render('{% icon "map-pin" %}')
        self.assertIn('<svg class="icon"', html)
        self.assertIn('aria-hidden="true"', html)
        self.assertIn('<path', html)

    def test_a_class_may_be_given(self):
        html = render('{% icon "users" "icon icon-lg" %}')
        self.assertIn('class="icon icon-lg"', html)

    def test_the_class_is_escaped(self):
        # A literal in a template is trusted; a variable is
        # not, so the class comes from the context here.
        html = render('{% icon "users" css %}', css='<script>')
        self.assertNotIn('<script>', html)
        self.assertIn('&lt;script&gt;', html)

    def test_a_path_is_refused(self):
        with self.assertRaises(ValueError):
            render('{% icon "../site" %}')

    def test_an_unknown_name_is_refused(self):
        with self.assertRaises(ValueError):
            render('{% icon "no-such-icon" %}')
