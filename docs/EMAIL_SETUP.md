# Email Channel Setup (Gmail IMAP/SMTP)

1. Enable **2-Step Verification** on the support Google account.
2. Create an **App Password** under Google Account → Security → App passwords.
3. Enable **IMAP** in Gmail settings.
4. Store `imap_host` (`imap.gmail.com`), `smtp_host` (`smtp.gmail.com`), `smtp_port` (`465`), `user`, and the App Password encrypted in the company's `channel_secrets_encrypted` DB field.
5. Set `ENABLE_EMAIL_POLLER=true` in `.env` to enable the 60-second background poller.
