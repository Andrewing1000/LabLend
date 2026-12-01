"""
Django command to unlock an account locked by failed login attempts.
"""
from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError

from core.audit import record_event
from core.models import SecurityEvent


class Command(BaseCommand):
    """Unlock an account locked by failed login attempts (D23).

    Las cuentas de usuario las desbloquea el administrador de seguridad
    desde la aplicación, con un enlace de restablecimiento (D24). Pero
    las cuentas de administrador de seguridad están excluidas de esa
    gestión a propósito (D27: ResetLinkView las rechaza), así que la
    única forma de recuperarlas es en el servidor. Hasta ahora eso
    obligaba a cambiar la contraseña con changepassword, que desbloquea
    de paso; este comando desbloquea sin tocarla, para el caso en que
    quien quedó fuera sí la recuerda y solo la escribió mal tres veces.
    """

    help = ('Unlock an account locked by failed login attempts, without '
            'changing its password. Use changepassword instead when the '
            'password was also forgotten.')

    def add_arguments(self, parser):
        parser.add_argument(
            'usuario',
            help='User ID (adm.xxx / usr.xxx) or email of the account.')

    def handle(self, *args, **options):
        User = get_user_model()
        usuario = options['usuario'].strip()
        # Se acepta el correo además del código de usuario porque quien
        # recupera la cuenta suele tener a mano el correo, no el código.
        campo = 'email' if '@' in usuario else 'username'
        try:
            user = User.objects.get(**{campo: usuario})
        except User.DoesNotExist:
            raise CommandError(f'No account with {campo} {usuario}.')

        intentos = user.failed_login_attempts
        if not user.is_locked and not intentos:
            self.stdout.write(
                f'{user.username} was not locked; nothing to do.')
            return

        user.locked_at = None
        user.failed_login_attempts = 0
        # La contraseña no se toca, así que password_changed_at tampoco:
        # desbloquear no debe estirar los 90 días de vigencia (D21).
        user.save(update_fields=['locked_at', 'failed_login_attempts'])

        # Queda en la bitácora (D28) como cualquier otro desbloqueo. El
        # origen lo distingue del que se hace con un enlace, porque este
        # no tiene a un administrador autenticado detrás: lo ejecuta quien
        # tiene acceso al servidor.
        record_event(SecurityEvent.ACCOUNT_UNLOCKED, target=user,
                     origen='unlock_account', intentos_previos=intentos)

        self.stdout.write(self.style.SUCCESS(
            f'{user.username} unlocked ({intentos} failed attempts '
            'cleared). Its password was not changed.'))
