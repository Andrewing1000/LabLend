"""
Password history (D22) and password links (D24, D26, D32)
"""
import hashlib
import logging
import secrets
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth.hashers import PBKDF2PasswordHasher
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django_password_validators.password_history.password_validation import (
    UniquePasswordsValidator,
)

from django_password_validators.password_character_requirements.password_validation import (  # noqa: E501
    PasswordCharacterValidator as PackageCharacterValidator,
)

from core.models import PasswordLink, SecurityParameters, User, logOut

logger = logging.getLogger(__name__)


class PasswordHistoryHasher(PBKDF2PasswordHasher):
    """Hasher for the password history (DPV_DEFAULT_HISTORY_HASHER).

    The history package compares hashes by equality, with a fixed salt per
    user and the iterations stored with it, so it needs a PBKDF2 hasher
    (Argon2 has no iterations to store). The iterations are fixed here
    instead of inherited, so a Django upgrade does not change them:
    1 000 000, Django's value for passwords, above OWASP's 600 000.
    """
    iterations = 1_000_000


class PasswordCharacterValidator:
    """Minimum letters, lowercase, uppercase, digits and special characters
    (D20), read from the security parameters (D33) on every check, so a
    change applies at once without restarting the server."""

    def __init__(self, special_characters="~!@#$%^&*()_+{}\":;'[]"):
        self.special_characters = special_characters

    def current(self):
        parameters = SecurityParameters.load()
        return PackageCharacterValidator(
            min_length_alpha=parameters.password_min_letters,
            min_length_lower=parameters.password_min_lowercase,
            min_length_upper=parameters.password_min_uppercase,
            min_length_digit=parameters.password_min_digits,
            min_length_special=parameters.password_min_special,
            special_characters=self.special_characters,
        )

    def validate(self, password, user=None):
        self.current().validate(password, user)

    def get_help_text(self):
        return self.current().get_help_text()


class PasswordHistoryValidator(UniquePasswordsValidator):
    """Reject the current password and the previous ones in the history.

    The history includes the current password, so 5 is the current
    password and the 4 before it. How many is a security parameter (D33):
    raising it applies to the passwords chosen from then on, because the
    package keeps only as many as the parameter said when each one was
    saved. The package's Spanish message says any past password is
    rejected, which is not true, so it is replaced.
    """

    def __init__(self):
        # Sin super().__init__: last_passwords se lee de los parámetros.
        pass

    @property
    def last_passwords(self):
        return SecurityParameters.load().password_history_count

    def validate(self, password, user=None):
        try:
            super().validate(password, user)
        except ValidationError as error:
            raise ValidationError(
                'La contraseña no puede ser igual a la actual ni a las '
                f'{self.last_passwords - 1} anteriores.',
                code=error.code,
            )

    def get_help_text(self):
        return (
            'La contraseña no puede ser igual a la actual ni a las '
            f'{self.last_passwords - 1} anteriores.'
        )


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def link_url(token):
    """Address of the web app page that opens the link."""
    return f'{settings.FRONTEND_URL}/?{urlencode({"enlace": token})}'


@transaction.atomic
def create_password_link(user, created_by):
    """Create a password link for user and return (link, token).

    An account that has never had a password gets an activation link
    (D26). Any other account gets a reset link (D24): its current
    password stops working at once, in case the account was compromised;
    that also closes its open sessions, because Django checks a hash of
    the password on every request. Earlier links that were not used stop
    working too. The token is returned only here: the database keeps its
    hash.
    """
    if user.activation_pending:
        purpose = PasswordLink.ACTIVATION
    else:
        purpose = PasswordLink.RESET
        user.set_unusable_password()
        user.save(update_fields=['password'])
        logOut(user)

    PasswordLink.objects.filter(user=user, used_at__isnull=True).delete()
    token = secrets.token_urlsafe(32)
    link = PasswordLink.objects.create(
        user=user,
        purpose=purpose,
        token_hash=hash_token(token),
        created_by=created_by,
        expires_at=timezone.now() + timedelta(
            hours=SecurityParameters.load().password_link_hours),
    )
    return link, token


def link_hours(link):
    """Hours from the creation of link to its expiry, as the email says
    them: the parameter may change after the link is created."""
    seconds = (link.expires_at - link.created_at).total_seconds()
    return max(1, round(seconds / 3600))


LINK_EMAILS = {
    PasswordLink.ACTIVATION: (
        'Active su cuenta de LabLend',
        'Se creó una cuenta de LabLend a su nombre. Para activarla, abra '
        'este enlace y elija su contraseña:',
    ),
    PasswordLink.RESET: (
        'Restablezca su contraseña de LabLend',
        'El administrador de seguridad generó un enlace para que elija una '
        'contraseña nueva. Su contraseña anterior ya no funciona. Abra este '
        'enlace:',
    ),
}


def send_link_email(link, token):
    """Send the link of token to the email of its account (D32).

    The email carries the link, never a password. Returns True if the
    mail server accepted it. A failure is logged without the link, and
    the caller tells the security admin to generate another one.
    """
    subject, intro = LINK_EMAILS[link.purpose]
    user = link.user
    body = (
        f'Hola, {user.nombres}:\n\n'
        f'{intro}\n\n'
        f'{link_url(token)}\n\n'
        f'Su código de usuario es {user.username}.\n\n'
        f'El enlace vence en {link_hours(link)} horas y sirve '
        'una sola vez. Nadie de LabLend le pedirá su contraseña.\n\n'
        'Si no esperaba este correo, avise al administrador de seguridad.\n'
    )
    try:
        send_mail(subject, body, None, [user.email])
    except Exception:  # cualquier fallo del servidor SMTP
        # Sin exc_info: la traza podría incluir el cuerpo con el enlace.
        logger.error('No se pudo enviar el enlace de %s a la cuenta %s.',
                     link.purpose, user.username)
        return False
    return True


def find_valid_link(token):
    """The unused, unexpired link for token, or None."""
    if not token:
        return None
    link = PasswordLink.objects.select_related('user').filter(
        token_hash=hash_token(str(token))).first()
    if link is None or not link.is_valid() or not link.user.is_active:
        return None
    return link


@transaction.atomic
def use_link(token, password):
    """Set password with the link of token and close the link.

    Returns the used link, or None if it is not valid. Raises
    ValidationError if the password does not satisfy the policy,
    history included; the link then stays usable.
    """
    link = find_valid_link(token)
    if link is None:
        return None
    # Bloquea la fila: dos envíos simultáneos no pueden usar el mismo enlace.
    link = PasswordLink.objects.select_for_update().get(pk=link.pk)
    if not link.is_valid():
        return None

    user = link.user
    validate_password(password, user=user)
    # set_password también desbloquea la cuenta (D23).
    link.unlocked_account = user.is_locked
    user.set_password(password)
    user.save()
    link.used_at = timezone.now()
    link.save(update_fields=['used_at'])
    return link


def register_failed_login(username):
    """Count a failed login for the account with username, if it exists
    and is not locked yet, and lock it on the last allowed attempt (D23).
    How many attempts are allowed is a security parameter (D33).

    Returns the account if this attempt locked it, else None. The counter
    is updated in the database, so simultaneous attempts all count.
    """
    accounts = User.objects.filter(username=username, locked_at__isnull=True)
    if not accounts.update(failed_login_attempts=F('failed_login_attempts')
                           + 1):
        return None
    newly_locked = accounts.filter(
        failed_login_attempts__gte=(
            SecurityParameters.load().login_max_failed_attempts),
    ).update(locked_at=timezone.now())
    return User.objects.get(username=username) if newly_locked else None


def is_locked(user):
    """Whether the account is locked, read from the database: the user
    object from authenticate() may have been changed in memory."""
    return User.objects.filter(pk=user.pk, locked_at__isnull=False).exists()


def register_successful_login(user):
    """A successful login restarts the count of failed attempts."""
    User.objects.filter(pk=user.pk).update(failed_login_attempts=0)
