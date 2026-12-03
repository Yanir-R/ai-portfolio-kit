# Trinity Legal

## Overview
A document and case management system, custom made for a small law office that specialises in real estate and land. It was specified in working sessions with lawyers who practise in that field, so the process inside the system follows how the office actually works and what it needs, not a generic template. That makes it a system fitted to one specific sector. It runs in the cloud, in Hebrew and right-to-left, and is in a live pilot with active clients.

Out of this work I now offer the same kind of tailored system to other small practices: law offices, accountants and similar professional offices.

At this stage it is full-stack product work and not yet AI work, and that is on purpose. It is how I build: first a system that works, then making sure it is reliable and does what the office needs and wants, and only after that adding AI on a base that has already proved itself. The system answers pains that many small offices know well: documents scattered across computers and email, not knowing which version is the latest, several people working on the same document, and information that has to stay safe and in order for years.

## Technical Details
- **Frontend**: Next.js 16, React 19, TypeScript
- **Backend**: Fastify 5, TypeScript
- **Database**: PostgreSQL 16 with row-level security
- **Desktop**: A .NET 10 add-on for Word and Excel on Windows
- **Cloud Platform**: Google Cloud - Cloud Run, Cloud SQL, Cloud Storage, Pub/Sub, Cloud Scheduler, Firebase Hosting
- **CI/CD**: GitHub Actions, secret scanning, AI code review on every pull request

## Key Features
- Several people can work on the same Word document without losing a version: edits are leased, commits are checked against the version they started from, and saved versions are never rewritten
- Each firm sees only its own data. The firm is taken from the session, enforced in the database on every route, and tested per endpoint
- Every uploaded file is scanned for malware before anyone can open it
- An existing archive of 56,607 files (33.8 GB) was imported with an audit trail, and a person approves what the importer could not decide
- Six scheduled jobs handle the background work

## Who may do what
Six roles, checked on the server for every request, not just hidden on screen:
- **Viewer**: reads matters and documents. Cannot edit, see a full ID number, delete, read the activity log or manage people.
- **Secretary**: reads, edits, uploads and sends to clients; sees full ID numbers (every view is logged). Can only request a deletion, not delete.
- **Lawyer**: everything a secretary can, plus deleting to the trash (restorable) and the activity log.
- **Office manager**: everything a lawyer can, plus inviting and removing people.
- **Firm owner**: everything, and is the only one who can open a support window for the developer.
- **Me, the developer**: sets up people, sees the activity log without client names, and never deletes anything. The firm can limit my access to matters and documents to a support window of 4, 24 or 72 hours that only the owner opens and closes; everything I do is marked in the log.

## How it is built
People (lawyers, secretaries, the owner) work in the browser app, the Word and Excel add-on, or the firm's Gmail. Every request goes through one server that checks who you are, which firm you belong to and what you may do, and logs the action. Behind it: the database, where each firm sees only its own data (enforced in the database itself), file storage that keeps every version as uploaded, and a malware scanner that wakes on every upload. Six scheduled jobs run in the background: database backup, checking files have not changed, a second scan, and clearing stuck uploads and locks.

## Three mechanisms that protect the work
- **Nobody overwrites anybody**: a document is taken on loan, edited in Word, and the save is checked against the version it started from; if someone saved meanwhile, a separate version is kept.
- **No file opens before a scan**: an upload stays unavailable until the scanner has passed it, with a second scan at night as a safety net.
- **The archive moved, and a person decided the hard cases**: the import tool mapped 56,607 files (33.8 GB), a person approved the sealed plan, and 651 files the tool could not place wait for a person rather than landing in a random matter.

## What was hard
- **Viewing every kind of file the office already keeps.** The archive holds PDFs, signed forms, ZIP files, saved emails and scans, and some previews showed Hebrew as symbols. **The fix:** There is a viewer for each kind, converting to PDF where needed, and a preview whose Hebrew broke is not shown at all. Scans got text recognition.
- **Importing the existing archive without duplicates.** Loading the same archive again should not import everything again, and the import sometimes created the same client twice. **The fix:** A repeat load sends only what is new, a duplicate client merges into the existing one, and every file that did not come in is listed once.
- **"Clear this field" and "the value is zero" were swapped.** A reminder set for the same day, for example, became no reminder. **The fix:** I fixed the order of the checks so each stays what it is, with a test that runs over every form.
- **A document sent to a model cannot carry identifying names and numbers.** **The fix:** Before AI processing, names and numbers are masked per case, with a key held by the office.

## Project Type
web-app

## Status
production

## Repository
Private Repository

## Media
/projects/trinity-legal.png

## Featured
false

## Category
Full-Stack Development & Client Work
