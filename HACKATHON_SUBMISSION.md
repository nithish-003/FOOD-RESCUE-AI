# FoodRescue AI – Save Food, Feed People

## Problem statement

Surplus prepared and packaged food is often discarded because restaurants,
NGOs, volunteers, and community organizations lack a coordinated digital
workflow.

## Proposed solution

FoodRescue AI connects food donors, NGOs, volunteers, and public audiences
through role-specific dashboards. Donations move through a deterministic
workflow, and NGO matching uses transparent Python scoring rather than an LLM
decision.

## Main features

- Restaurant donation creation and editing
- Validated food image upload
- Optional Gemini image analysis with safety uncertainty
- Deterministic NGO matching with explanations
- Volunteer task assignment and delivery tracking
- NGO delivery confirmation
- Public donation, NGO, and impact discovery
- Admin monitoring and safe moderation

## AI integration

Gemini is used only for optional visual food-image suggestions. It does not
make matching or donation decisions. Those decisions use deterministic
category, quantity, deadline, coordinates/address, demand, and availability
rules.

## Technology stack

- FastAPI
- SQLAlchemy
- SQLite locally; PostgreSQL in production
- Pydantic
- JWT authentication
- HTML, CSS, Bootstrap, and vanilla JavaScript
- Google Gemini Vision API

## Architecture

The frontend is a static responsive application. FastAPI provides protected and
public APIs backed by SQLAlchemy. SQLAlchemy models represent users,
organizations, donations, NGO matches, and delivery tasks. Status transitions
are validated in backend services.

## Social impact

The platform can help organizations coordinate surplus food redistribution,
reduce avoidable waste, and improve delivery visibility. This repository does
not claim real-world impact totals without confirmed platform data.

## Impact metric

Food rescued and completed deliveries include only NGO-confirmed donations.
Estimated meals is clearly marked as an estimate and uses unit-specific
conversion rules documented in the README.

## Future scope

- Real-time map/GPS integration
- SMS or push notifications
- Verified background checks
- Scheduled recurring donations
- Warehouse and cold-chain workflows
- Analytics export
- Formal database migration tooling

## Demo outline

1. Restaurant registration and login
2. Create and optionally analyze a food donation
3. NGO login, smart match review, and acceptance
4. Volunteer login, task acceptance, pickup, and delivery updates
5. NGO receipt confirmation
6. Restaurant status verification
7. Public impact dashboard
8. Admin monitoring and moderation

## Demo script

"We begin with a restaurant creating a verified donation. The optional Gemini
feature suggests information from an image, but the restaurant confirms every
field. An NGO reviews deterministic matches and accepts one donation. The
platform creates one delivery task, and only one volunteer can accept it. The
volunteer records pickup and delivery. The NGO confirms receipt. The public
impact page then includes the confirmed donation only."
