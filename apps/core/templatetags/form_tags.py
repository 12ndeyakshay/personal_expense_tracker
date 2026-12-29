"""Our own template tag for drawing form fields in Bootstrap style."""
from django import forms, template

register = template.Library()


@register.inclusion_tag("partials/field.html")
def bootstrap_field(field):
    """Usage: {% load form_tags %} {% bootstrap_field form.email %}"""
    widget = field.field.widget
    is_checkbox = isinstance(widget, forms.CheckboxInput)
    if is_checkbox:
        css_class = "form-check-input"
    elif isinstance(widget, forms.Select):
        css_class = "form-select"
    else:
        css_class = "form-control"
    if getattr(widget, "input_type", "") == "color":
        css_class += " form-control-color"
    if field.errors:
        css_class += " is-invalid"  # Bootstrap's red border
    return {
        "field": field,
        "input": field.as_widget(attrs={"class": css_class}),
        "is_checkbox": is_checkbox,
        # Menus and checkboxes always hold a choice, so "(optional)" would confuse.
        "show_optional": css_class.startswith("form-control") and not field.field.required,
    }
