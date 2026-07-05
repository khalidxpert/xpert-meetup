# Xpert Meetup

An events platform by XpertCreation, built for the Pi Network ecosystem — like Meetup.com. Organizers create groups and schedule free or paid events; attendees RSVP, paying in Pi when there's a price.

**Status: working beta, Testnet.**

---

## What this does today

| Capability | Status |
|---|---|
| Create groups (category, city) and events (online or in-person) | ✅ Working |
| Browse events — search, city filter, personalized ranking | ✅ Working |
| Free events RSVP instantly; paid events pay via real Pi | ✅ Working |
| Automatic waitlisting when an event is full | ✅ Working |
| 5% platform commission on paid RSVPs | ✅ Working |
| Event boost / pin-to-top (paid, 7 days) | ✅ Working |
| Ticket codes for paid RSVPs (entry verification) | ✅ Working |
| Attendee list view for organizers | ✅ Working |
| Cancellation and reviews (verified attendees only) | ✅ Working |
| Organizer wallet — balance, ledger, manual withdrawal requests | ✅ Working |
| Automatic Pi payout to organizers (App-to-User payments) | ❌ Not built — same Mainnet limitation as the rest of this ecosystem |

## How it works

1. An organizer creates a group, then schedules events under it — free or with a Pi price.
2. Attendees RSVP. Free events confirm immediately; paid events require a Pi payment first.
3. If an event is full, new RSVPs go to a waitlist automatically.
4. The platform takes a 5% commission on paid RSVPs — organizers see 95% net in their wallet.
5. Paid attendees get a ticket code (e.g. `EV000001`) organizers can check at the door via the attendee list.

## Fees

Free events are always free — no commission. Paid events: attendees pay exactly the listed price, platform takes 5% when the RSVP is paid.

## Why payouts are manual

Pi Network's App-to-User (A2U) payment API isn't yet available for real (Mainnet) Pi. Organizers request a withdrawal with their Pi wallet address, and an admin sends it manually, recording the transaction in Django admin (`/admin/meetup/meetupwithdrawal/`).

## Known limitations

- No automated refund flow for paid events.
- No in-app messaging between organizers and attendees (uses whatever contact info attendees provide directly).
- Automatic A2U payouts aren't built, pending Pi Network Mainnet support.

## Repository layout

```
backend/meetup/    Django app - models, views, urls, admin, migrations
frontend/           React component - MeetupMarketplace
```

## License

MIT — see `LICENSE`.
