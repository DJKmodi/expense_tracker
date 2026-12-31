# Authentication setup

## Google sign-in

1. Create an OAuth 2.0 web client in Google Cloud Console and configure the app's authorized origin.
2. Add this authorized redirect URI, replacing the host with the deployed site's exact HTTPS origin:
   `https://YOUR_DOMAIN/accounts/google/login/callback/`
   For local development, use `http://localhost:8000/accounts/google/login/callback/`.
3. Set `GOOGLE_OAUTH_CLIENT_ID` and `GOOGLE_OAUTH_CLIENT_SECRET` in the application's environment. Do not commit real credentials.
4. Restart the application. The Google buttons appear only when both values are set.

The callback URL must exactly match the URI registered with Google. Google authentication cannot complete until valid client credentials and a matching redirect URI are configured.

## Password reset email

In production, configure the environment with:

- `DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`
- `EMAIL_HOST` and `EMAIL_PORT`
- `EMAIL_HOST_USER` and `EMAIL_HOST_PASSWORD`
- `EMAIL_USE_TLS=True` for STARTTLS, or `EMAIL_USE_SSL=True` for implicit TLS (do not enable both)
- `DEFAULT_FROM_EMAIL` with a sender authorized by the mail provider

When no SMTP host is configured, the development console email backend is used; reset messages are printed to the server console and are not delivered to an inbox. The reset page intentionally uses a generic confirmation for unknown email addresses.
