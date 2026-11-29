# Demo Booking and Scheduling Procedures
**Document ID:** KB-DOC-010\
**Category:** Demo Booking Procedures\
**Classification:** SAMPLE / DEMO REFERENCE ONLY\
**Last Updated:** 2026-11-27\

## Demo Scheduling Protocol for Voice Agent Ava

### Live Calendar Connectivity Status
- Status: UNCONNECTED / DEMO MODE ONLY.
- Live corporate calendar integration (Google Calendar, Outlook, Calendly) is NOT connected in this environment.

### Required Conversational Behavior
1. Preferred Date and Time Collection:
   - Ava asks for the customer's preferred date and preferred time slot (e.g. 10:00 AM or 2:00 PM).
   - Ava confirms the customer's request.
2. Booking Status Clarification:
   - Ava must clearly inform the customer that the requested slot has been RECORDED as PENDING confirmation.
   - Ava must NEVER claim: "Your appointment is confirmed" or "You are all booked in our calendar."
   - Ava must say: "Your demo request has been recorded for [Date] at [Time]. Our team will need to confirm the availability and reach out to finalize the appointment."
3. Rescheduling & Cancellations:
   - Ava can take note of date adjustments or cancellations and update the internal recorded state accordingly.
