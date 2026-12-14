# FoodRescue AI — Save Food, Feed People

## Public and Admin dashboards
DEPLOYMENT LINK: https://foodrescue-ai-five.vercel.app/
- Public impact and discovery page: `http://127.0.0.1:5500/public.html`
- Admin dashboard: `http://127.0.0.1:5500/dashboards/admin.html`

The public API safely exposes only available donations, public NGO location
details, and verified platform impact totals. It does not expose pickup
addresses, restaurant or NGO private contacts, internal notes, or account
information. The admin APIs require an authenticated account with the `admin`
role.

Create the initial administrator with:

```powershell
python -m backend.app.create_admin
```

### Impact formula

Impact is calculated only from NGO-confirmed delivery tasks (`confirmed`
status). `food_rescued_quantity` is the sum of recorded quantities on those
confirmed donations. The estimated meals figure uses:

- servings or portions: quantity as meals
- kilograms: quantity × 4
- grams: quantity / 200
- boxes or trays: quantity × 10
- packages or liters: quantity × 4

This is an estimate, not an exact meal count. An empty database reports zero
for every impact metric.

### Public and admin endpoints

- `GET /api/public/donations`
- `GET /api/public/donations/{id}`
- `GET /api/public/ngos`
- `GET /api/public/ngos/{id}`
- `GET /api/public/impact`
- `GET /api/admin/overview`
- `GET /api/admin/users`
- `PATCH /api/admin/users/{id}/active`
- `GET /api/admin/donations`
- `PATCH /api/admin/donations/{id}/moderate`
- `PATCH /api/admin/organizations/{id}/moderate`
- `GET /api/admin/activity`
- `GET /api/admin/reports`

FoodRescue AI brings restaurants, NGOs, volunteers and community members
together around food rescue. The project includes a responsive public landing
page, account registration and login connected to the FastAPI authentication
API, a restaurant donation dashboard, and a SQLite/SQLAlchemy database.

## Frontend pages

- `frontend/index.html` — product landing page, how-it-works overview, user
  roles and zero-valued impact placeholders.
- `frontend/login.html` — login form connected to `POST /api/auth/login`.
- `frontend/register.html` — role-based registration connected to
  `POST /api/auth/register`.
- `frontend/about.html` — the food-waste problem and the platform approach.
- `frontend/contact.html` — contact form demo; it does not send or store
  messages.
- `frontend/dashboards/restaurant.html` — restaurant-only donation management
  dashboard. Restaurant accounts are redirected here after login.

The shared styles are in `frontend/css/`. Reusable API, session and page
behavior is in `frontend/js/`. The interface uses Bootstrap 5, Bootstrap Icons
and food imagery from CDNs; no Node.js or build step is required.

## Frontend structure

```text
frontend/
├── about.html
├── contact.html
├── dashboards/
│   └── restaurant.html
├── index.html
├── login.html
├── register.html
├── css/
│   ├── auth.css
│   ├── responsive.css
│   ├── restaurant.css
│   └── style.css
└── js/
    ├── api.js
    ├── auth.js
    ├── config.js
    ├── contact.js
    ├── login.js
    ├── register.js
    └── restaurant.js
```

## Backend API and authentication

The API base URL is centralized in `frontend/js/config.js`. It defaults to
`http://127.0.0.1:8000`; change `apiBaseUrl` there when using a different
backend URL. The backend CORS allowlist includes the local static-server origin
`http://127.0.0.1:5500`.

- `POST /api/auth/register` accepts `full_name`, `email`, `password`, `phone`,
  and `role`. Restaurant and NGO accounts also send an `organization` object
  containing matching `organization_type`, `name`, `description`, `address`,
  `city`, `state`, `pincode`, and `contact_number`.
- `POST /api/auth/login` accepts `email` and `password`, returning
  `access_token`, `token_type`, `expires_in`, and a safe `user` profile.
- `GET /api/auth/me` accepts `Authorization: Bearer <access_token>`.

The frontend stores the JWT in `sessionStorage` for the current browser tab,
never stores passwords, and clears the session on logout or an expired-token
response. Session storage reduces persistence but does not protect against
cross-site scripting; use HTTPS in production and keep frontend dependencies
current. The backend remains authoritative for user identity and permissions.

SQLite is stored in the project root by default. Tables are initialized when
FastAPI starts; existing database records are not deleted. Passwords are
hashed with bcrypt and the API does not return password hashes.

The supported account roles are `admin`, `restaurant`, `ngo`, `volunteer`, and
`public`. Public registration does not accept the admin role. To create the
initial administrator, run `python -m backend.app.create_admin` from the
project root after configuring `.env`; the utility prompts for credentials
without echoing the password.

## Restaurant donations

The restaurant dashboard requires a valid bearer token and a restaurant
account linked to a restaurant organization. It shows the account's own
donations, database-backed status totals, search and status filters, and a
read-only restaurant profile. Restaurants can create, edit available
donations, and cancel donations that have not been picked up. Cancellation
retains the record with a `cancelled` status. Restaurant APIs cannot advance
donations through NGO or volunteer workflow statuses.

Donation endpoints:

- `POST /api/donations/` — create a donation.
- `GET /api/donations/mine` — list only the authenticated restaurant owner's
  donations.
- `GET /api/donations/overview` — restaurant profile and real donation totals
  for the dashboard.
- `GET /api/donations/{id}` — read an owned donation.
- `PATCH /api/donations/{id}` — edit an owned donation while it is available.
- `DELETE /api/donations/{id}` — cancel an eligible owned donation; this is a
  soft cancellation, not a row deletion.
- `POST /api/donations/images` — upload a JPG, JPEG, PNG, or WEBP food image.
- `GET /api/donations/images/{filename}` — retrieve an image for its owning
  restaurant account.

The create request uses `food_name`, `description`, `category`, `quantity`,
`unit`, `preparation_time`, `pickup_deadline`, `handling_instructions`, and
`pickup_address`. An optional image is first uploaded; its returned
`image_path` can then be included in the donation request. Image extensions,
MIME types, actual image contents, dimensions, and size are validated by the
backend. Uploaded filenames are generated by the server, image retrieval is
authenticated and owner-scoped, and uploaded files are excluded from Git.

`MAX_UPLOAD_SIZE` in `.env` controls the server limit in bytes and defaults to
10 MiB. The browser's preliminary file-size check is set to the same 10 MiB in
`frontend/js/config.js`; if you change the server limit, update that UI check
as well. The configured `UPLOAD_DIR` defaults to `backend/uploads`.

## Volunteer delivery tracking

When an NGO accepts a donation, the backend creates one delivery task. Only
one volunteer can accept it. Volunteers can mark assigned tasks as picked up
and delivered, while the accepting NGO confirms receipt. Restaurant and NGO
dashboards display volunteer and status information. Tracking is status-based;
no GPS location is fabricated or displayed.

Volunteer APIs are under `/api/volunteers`. The volunteer dashboard is
`/dashboards/volunteer.html`.

## AI Food Analyzer

Restaurant accounts can select a JPG, PNG, or WEBP food photo in **Create
Donation** and run **Analyze Food Image**. The server validates the file,
sends it to Google Gemini Vision in memory, and returns optional suggestions
for food name, supported category, description, visually estimated quantity
and unit, handling guidance, confidence, and uncertainty notes. Analysis is
not a submission or approval. Restaurant users review the suggestions, use
**Apply Suggestions** if appropriate, edit every field, verify the quantity,
and publish the donation normally.

Set `GEMINI_API_KEY` in `.env` to enable analysis. Obtain a key from Google AI
Studio at <https://aistudio.google.com/app/apikey>, create or select a project,
and copy the API key into the private `.env` file. Optional settings include
`GEMINI_MODEL` (default `gemini-2.0-flash`) and `GEMINI_TIMEOUT_SECONDS`
(default `30`). Never commit `.env` or expose the key in frontend code or API
responses.

AI suggestions are estimates based on the image only. The analyzer must not
certify freshness or safety, determine expiry or preparation dates, claim a
storage temperature, guarantee allergen or contamination absence, or present
hidden ingredients or nutrition facts as verified. The restaurant remains
responsible for confirming preparation time, pickup deadline, quantity, actual
handling conditions, ingredients, allergens, and donation suitability.

## Windows PowerShell setup

Run from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a private, stable `SECRET_KEY` in `.env`. Generate a value with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Paste the generated value into `.env`; do not commit that file. If no key is
configured, development uses a temporary key which changes on restart.

If PowerShell blocks activation, allow it for the current terminal session and
activate again:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
.\.venv\Scripts\Activate.ps1
```

## Start the application

Start the backend in one PowerShell terminal:

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in another terminal from the project root:

```powershell
python -m http.server 5500 --directory frontend
```

Open the landing page at <http://127.0.0.1:5500/>. Other pages are available at
`/login.html`, `/register.html`, `/about.html`, `/contact.html`,
`/dashboards/restaurant.html`, `/dashboards/ngo.html`, and
`/dashboards/volunteer.html`. API documentation is at
<http://127.0.0.1:8000/docs>.

## Test registration, login and donations

1. Open `/register.html`, select a role, and complete the required fields.
   Restaurant and NGO registration also require organization details.
2. Sign in at `/login.html` with the restaurant account. The login and
   current-user APIs are called, and restaurant accounts are redirected to
   `/dashboards/restaurant.html`.
3. Use **Create Donation** to enter food, quantity, preparation and pickup
   information. Optionally upload a food image, then publish the donation.
   **My Donations** supports searching, status filtering, refreshing, editing
   available donations, and cancelling eligible donations. The Profile page
   displays the restaurant organization details.
4. Sign in with another role to receive a role-specific confirmation; the
   restaurant dashboard is not available to other roles.
5. Use the sign-out control to clear the tab's session token.
6. Open `/contact.html` to try its local-only demo form. Submitting it does not
   send a message.

Run the backend tests from the project root:

```powershell
python -m pytest -q
```

Use the interactive API documentation at <http://127.0.0.1:8000/docs> to inspect
the donation schemas and endpoints. Authenticate with a restaurant bearer
token there before trying the protected endpoints.

## Architecture

FoodRescue AI uses a static HTML/CSS/JavaScript frontend and FastAPI backend.
SQLAlchemy models users, organizations, donations, NGO matches, delivery tasks,
and decline records. JWT authentication and role dependencies protect
role-specific APIs. SQLite is the default local database; PostgreSQL is
supported for production.

## Screenshots

Add deployed screenshots here before final hackathon submission:

- Landing and public impact page
- Restaurant donation dashboard
- NGO matching dashboard
- Volunteer delivery dashboard
- Admin operations dashboard

## Deployment

See [DEPLOYMENT.md](DEPLOYMENT.md) for Render, PostgreSQL, Vercel, frontend API
configuration, health checks, migrations, secrets, and persistent upload
limitations.

Use [HACKATHON_SUBMISSION.md](HACKATHON_SUBMISSION.md) for the submission
problem statement, demo outline, architecture, future scope, and demo script.

`render.yaml` and `Procfile` provide backend hosting examples. `vercel.json`
provides static frontend headers. No deployment or publication is automatic.
