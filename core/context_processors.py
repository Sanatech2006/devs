from django.conf import settings


def institution_context(request):
    """Expose configurable institution branding and academic session labels to templates."""
    return {
        'INSTITUTION_NAME': getattr(settings, 'INSTITUTION_NAME', 'Jamal Mohamed College'),
        'INSTITUTION_ADDRESS': getattr(
            settings,
            'INSTITUTION_ADDRESS',
            '7, Race Course Road, Kaja Nagar, Tiruchirappalli, Tamil Nadu 620020, India.',
        ),
        'ACADEMIC_SESSION_LABEL': getattr(settings, 'ACADEMIC_SESSION_LABEL', '2025-2026'),
        'DEBUG': settings.DEBUG,
    }
