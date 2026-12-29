# API Overview

- **Health**: `GET /health`, `GET /ready`
- **Auth**: `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `POST /auth/accept-invite`, `POST /auth/forgot-password`, `POST /auth/reset-password`, `GET /me`
- **Super Admin**: `GET/POST /admin/plans`, `GET/POST /admin/companies`, `PATCH /admin/companies/{id}`, `POST /admin/companies/{id}/suspend|activate|invite-admin`, `GET /admin/usage`
- **Company Admin**: `GET /team`, `POST /team/invite`, `PATCH /team/{user_id}`, `GET/PATCH /settings`, `POST /settings/rotate-api-key`, `GET /audit-logs`
- **Products & Manuals**: `GET/POST /products`, `GET/PATCH/DELETE /products/{id}`, `POST /products/{id}/manuals`, `GET /manuals/{id}`, `GET /manuals/{id}/packets`, `PATCH/DELETE /packets/{id}`, `POST /manuals/{id}/reprocess`
- **Tickets & Warranty**: `POST /sales-records/upload`, `GET /tickets`, `GET /tickets/{id}`, `PATCH /tickets/{id}/status`, `PATCH /tickets/{id}/assign`, `POST /tickets/{id}/notes`
- **Dashboard**: `GET /conversations`, `GET /conversations/{id}`, `POST /conversations/{id}/takeover|handback|reply|close`, `GET /customers`, `DELETE /customers/{id}`, `GET /analytics`, `GET /notifications`
- **Legacy / Channel**: `POST /chat`, `POST /kb/{tenant_id}`, `GET /tickets/{tenant_id}`, `GET/POST /webhook/whatsapp`
