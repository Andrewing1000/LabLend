/// Enlace de contraseña que genera el servidor (D24, D26). El servidor lo
/// envía al correo de la cuenta (D32) y guarda solo su hash: la aplicación
/// nunca recibe la dirección, solo a qué correo se envió.
class PasswordLink {
  static const String activation = 'activacion';
  static const String reset = 'restablecimiento';

  final String username;
  final String purpose;

  /// Correo al que se envió el enlace. Vacío al revisar un enlace.
  final String email;

  /// Si el servidor de correo aceptó el envío.
  final bool emailSent;

  const PasswordLink(
      {required this.username,
      required this.purpose,
      this.email = '',
      this.emailSent = false});

  bool get isActivation => purpose == activation;

  factory PasswordLink.fromJson(String username, Map<String, dynamic> data) {
    return PasswordLink(
        username: username,
        purpose: data['purpose'],
        email: data['email'] ?? '',
        emailSent: data['email_sent'] == true);
  }
}
