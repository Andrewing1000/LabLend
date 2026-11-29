import 'package:flutter/material.dart';
import 'package:frontend/models/PasswordLink.dart';
import 'package:frontend/models/SecurityParameters.dart';
import 'package:frontend/themes/AppTheme.dart';

/// Informa al administrador de seguridad a qué correo se envió el enlace de
/// activación (D26) o de restablecimiento (D24). El enlace va solo a ese
/// correo (D32): ni la aplicación ni el administrador lo ven.
Future<void> showPasswordLinkDialog(
    BuildContext context, PasswordLink link) async {
  final what = link.isActivation
      ? 'Con él, ${link.username} elegirá su contraseña y activará su cuenta.'
      : 'Con él, ${link.username} elegirá una contraseña nueva.';
  final title = link.isActivation
      ? 'Enlace de activación'
      : 'Enlace de restablecimiento';

  final Widget message;
  if (link.emailSent) {
    message = Text.rich(
      TextSpan(children: [
        const TextSpan(text: 'Se envió el enlace a '),
        TextSpan(
            text: link.email,
            style: TextStyle(
                fontWeight: FontWeight.w600, color: AppColors.textPrimary)),
        TextSpan(text: '. $what'),
      ]),
      style: TextStyle(fontSize: 14, height: 1.5, color: AppColors.textSecondary),
    );
  } else {
    message = Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.warning_amber_rounded, size: 20, color: AppColors.warning),
        const SizedBox(width: AppSpacing.sm),
        Expanded(
          child: Text(
            'No se pudo enviar el correo a ${link.email}. Revise la '
            'configuración del correo del servidor y vuelva a generar el '
            'enlace desde la edición de la cuenta.',
            style: TextStyle(fontSize: 14, height: 1.5, color: AppColors.textSecondary),
          ),
        ),
      ],
    );
  }

  await showDialog(
    context: context,
    barrierDismissible: false,
    builder: (context) => AlertDialog(
      title: Text(link.emailSent ? '$title enviado' : title),
      content: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 460),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            message,
            if (link.emailSent) ...[
              const SizedBox(height: AppSpacing.md),
              Text(
                'Vence en ${PasswordPolicy.current.value.linkHours} horas y sirve '
                'una sola vez. Si no llega, '
                'genere otro desde la edición de la cuenta: el anterior '
                'dejará de funcionar.',
                style: TextStyle(fontSize: 12, height: 1.5, color: AppColors.textMuted),
              ),
            ],
          ],
        ),
      ),
      actions: [
        FilledButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Listo'),
        ),
      ],
    ),
  );
}
