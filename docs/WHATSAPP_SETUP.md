# WhatsApp Cloud API Setup

1. Open [Meta for Developers](https://developers.facebook.com/) and create a Business app.
2. Add the **WhatsApp** product and obtain your test `phone_number_id` and temporary/permanent access token.
3. Copy your app's **App Secret** and set `WA_APP_SECRET` (or store per-company encrypted secrets in the DB).
4. Set `WA_VERIFY_TOKEN` in `.env` to a random string.
5. Start a local tunnel: `cloudflared tunnel --url http://localhost:8000`.
6. Set the Meta webhook callback URL to `https://<your-tunnel>/webhook/whatsapp` with your `WA_VERIFY_TOKEN` and subscribe to `messages`.
7. Never commit tokens or secrets to Git.
