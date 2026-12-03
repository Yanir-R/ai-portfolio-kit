# Trinity CRM

## Overview
An appointment and customer management app for hair salons, Hebrew-first and built for the phone. It is a full-stack project, not an AI showcase: a working prototype that runs entirely on Cloudflare's free services.

## Technical Details
- **Frontend**: React 19, Vite, React Router, TypeScript
- **Backend**: Hono on a single Cloudflare Worker
- **Database**: Cloudflare D1 with Drizzle ORM
- **Testing**: Vitest and Playwright audit scripts

## Key Features
- Many salons on one system, kept apart: the server decides which salon a request belongs to and never accepts that from the browser
- Public booking page per salon
- Completing an appointment is safe to repeat: it happens once, however many times the button is pressed
- Customers are grouped by how long it has been since their last visit, so the salon sees who is due and who is at risk of leaving
- SMS sits behind an interface and is mocked for now

## What was hard
- **The users do not know CRM systems.** The requirement was that it be very simple for hair stylists. **The fix:** Keep only what a salon needs in a working day. There is no head-office back end at this stage, every setting sits under "More", and staff are names on the calendar rather than separate accounts.
- **The login limit counted successful logins too.** In testing it locked the account, and in real use it would have locked a salon that logs in all day from one connection. **The fix:** Now only failed attempts count, with a test that catches it if it returns.
- **Automatic messages in Israel.** There is no free route for automatic SMS, and the law draws a line: booking confirmations and reminders are allowed, but a "come back" message is advertising and needs prior consent and a way to opt out. **Where it stands:** SMS is still a mock, and the choice of provider is open.
- **A Hebrew interface that can speak another language.** **The fix:** All text moved into language files, with a test that both languages are complete, and the page direction follows the salon's language. Phone numbers are normalised, so two spellings of one number are one client.

## Project Type
web-app

## Status
in-development

## Repository
Private Repository

## Media
/projects/trinity-crm.png

## Featured
false

## Category
Full-Stack Development
