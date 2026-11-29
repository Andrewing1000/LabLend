from rest_framework import throttling

from core.models import SecurityParameters


class ParameterRateThrottle(throttling.UserRateThrottle):
    """A per-minute limit read from the security parameters (D33) on every
    request, so a change applies at once without restarting the server."""

    parameter = None

    def get_rate(self):
        per_minute = getattr(SecurityParameters.load(), self.parameter)
        return f'{per_minute}/min'


class LogInThrottle(ParameterRateThrottle):

    scope = 'login'
    parameter = 'login_attempts_per_minute'

    def get_cache_key(self, request, view):

        if 'username' not in request.data:
            return None
        username = str(request.data['username']).lower()

        # Se limita cualquier código, exista o no: si solo se limitaran los
        # existentes, la respuesta 429 revelaría cuáles están registrados (D12).
        if request.user.is_authenticated and request.user.username == username:
            return None

        return self.cache_format % {
            'scope': self.scope,
            'ident': username
        }


class CurrentPasswordThrottle(ParameterRateThrottle):
    """Limit the attempts to confirm the current password in /user/me/.

    Without it, a stolen session could try passwords there without the
    login limit (D14, as D30 for HTTP Basic).
    """

    scope = 'current_password'
    parameter = 'current_password_attempts_per_minute'

    def get_cache_key(self, request, view):
        if 'current_password' not in request.data:
            return None
        return self.cache_format % {
            'scope': self.scope,
            'ident': request.user.pk,
        }
