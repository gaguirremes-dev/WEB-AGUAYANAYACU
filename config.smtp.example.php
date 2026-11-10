<?php
/**
 * PLANTILLA de credenciales SMTP.
 *
 * En el servidor de producción:
 *   1. Copia este archivo como  config.smtp.php
 *   2. Reemplaza los valores de ejemplo con las credenciales reales.
 *
 * config.smtp.php está excluido del repositorio (.gitignore) para no exponer
 * la contraseña en Git.
 */
define('SMTP_HOST', 'mail.tudominio.com');
define('SMTP_PORT', 465);                              // 465 = SSL implícito, 587 = STARTTLS
define('SMTP_USER', 'reclamaciones@aguayanayacu.com');
define('SMTP_PASS', 'TU_CONTRASEÑA_AQUI');
define('SMTP_FROM_NAME', 'Agua Yana Yacu');

// A dónde llegan las notificaciones internas de nuevos reclamos
define('EMPRESA_NOTIF_EMAIL', 'reclamaciones@aguayanayacu.com');

// ── hCaptcha (Libro de Reclamaciones) ────────────────────────────────────────
define('HCAPTCHA_SITE_KEY',   'TU_SITE_KEY_AQUI');
define('HCAPTCHA_SECRET_KEY', 'TU_SECRET_KEY_AQUI');

// ── Seguridad del Libro de Reclamaciones (TODO OPCIONAL) ─────────────────────
// Si no defines estas constantes se usan los valores por defecto que se muestran aquí.

// Sal para anonimizar las IP: solo se guarda un hash SHA-256 salado, nunca la IP.
// Déjala vacía y el sistema crea una clave aleatoria propia (reclamaciones/install.key).
define('IP_HASH_SALT', '');

// Límites anti-spam
define('RATE_LIMIT_MAX',      1);     // envíos por IP dentro de la ventana
define('RATE_LIMIT_WINDOW',   1800);  // ventana en segundos (1800 = 30 minutos)
define('RATE_LIMIT_DAY_MAX',  5);     // envíos por IP cada 24 horas
define('SITE_LIMIT_HOUR_MAX', 20);    // envíos de todo el sitio por hora
define('SITE_LIMIT_DAY_MAX',  80);    // envíos de todo el sitio por día

// Verificación del certificado TLS del servidor SMTP. Mantenlo en true.
// Ponlo en false SOLO si los correos dejan de enviarse porque el certificado del
// servidor no coincide con SMTP_HOST (sigue cifrado, pero no valida la identidad del servidor).
define('SMTP_VERIFY_TLS', true);
