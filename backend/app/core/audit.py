"""
Security event log (D28) and application event log (D34): one helper per
log, so every event is recorded the same way.
"""
import re

from core.models import ApplicationEvent, SecurityEvent

# Solo se guarda el texto de un inicio de sesión fallido si tiene la forma
# de un código de usuario: así no queda registrada una contraseña escrita
# por error en el campo de usuario.
USER_ID_FORMAT = re.compile(r'^(adm|usr)\.[a-z]+[0-9]*$')


def client_ip(request):
    """IP address of the request, or None.

    Uses REMOTE_ADDR only: X-Forwarded-For can be forged by the client.
    Behind a reverse proxy (D8) this must read the proxy's header instead.
    """
    if request is None:
        return None
    return request.META.get('REMOTE_ADDR') or None


def username_of(user):
    return getattr(user, 'username', '') or ''


def record_event(event_type, request=None, actor=None, target=None,
                 **detail):
    """Add one row to the security event log.

    actor defaults to the authenticated user of the request. Never pass
    passwords in detail.
    """
    if actor is None and request is not None \
            and request.user.is_authenticated:
        actor = request.user
    return SecurityEvent.objects.create(
        event_type=event_type,
        actor=actor,
        actor_username=username_of(actor),
        target=target,
        target_username=username_of(target),
        ip=client_ip(request),
        detail=detail,
    )


def record_app_event(event_type, request, obj, label=None, **detail):
    """Add one row to the application log (D34) for an operation on obj
    (a loan, item, brand or category) made by the user of the request.

    label names obj in the log; by default, str(obj)."""
    actor = request.user if request.user.is_authenticated else None
    return ApplicationEvent.objects.create(
        event_type=event_type,
        actor=actor,
        actor_username=username_of(actor),
        object_id=obj.pk,
        object_label=(label or str(obj))[:255],
        ip=client_ip(request),
        detail=detail,
    )


def snapshot(instance, fields):
    """{field: value} of the instance, to compare before and after an
    update. Foreign keys and many-to-many fields become text."""
    values = {}
    for field in fields:
        value = getattr(instance, field)
        if hasattr(value, 'all'):
            value = sorted(str(related) for related in value.all())
        elif value is not None and not isinstance(value, (str, int, bool)):
            value = str(value)
        values[field] = value
    return values


def changes(before, after):
    """{field: [before, after]} for the fields that changed."""
    return {field: [before[field], after[field]]
            for field in before if before[field] != after[field]}


def safe_attempted_username(value):
    """The typed User ID if it has the User ID format, else ''."""
    value = str(value or '').strip().lower()
    return value if USER_ID_FORMAT.match(value) else ''
