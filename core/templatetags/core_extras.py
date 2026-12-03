from django import template

register = template.Library()


@register.filter(name='get_item')
def get_item(mapping, key):
    """Return mapping[key] safely in O(1) for template dict lookups."""
    if mapping is None:
        return None
    return mapping.get(key)


@register.simple_tag(takes_context=True)
def query_transform(context, **kwargs):
    """Return URL-encoded query string preserving current GET parameters with overrides."""
    request = context.get('request')
    if not request:
        return ''
    updated = request.GET.copy()
    for key, val in kwargs.items():
        if val is None or val == '':
            updated.pop(key, None)
        else:
            updated[key] = val
    return updated.urlencode()
