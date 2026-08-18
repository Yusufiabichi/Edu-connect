# EduConnect

EduConnect is a simple, monolithic web-based student-teacher interaction platform for a Computer Science department. It is an academic project, so the code should remain easy to read, explain, and demonstrate.

## Required stack

- Python with Flask
- SQLite for the MVP database
- SQLAlchemy / Flask-SQLAlchemy for database access
- Flask-Login for authentication and session handling
- Werkzeug password hashing; never store plain-text passwords
- Jinja2 server-rendered templates
- Bootstrap 5, with HTML/CSS and only necessary JavaScript

## Architecture and scope

- Keep the application monolithic, simple, and beginner-friendly.
- Use conventional Flask routes, models, forms/request validation, and Jinja templates.
- Prefer straightforward CRUD operations and small, understandable business-logic functions.
- Do not add React, Vue, Angular, Node.js, MongoDB, Redis, Docker, WebSockets, microservices, or unrequested features.
- Do not introduce complexity that is difficult to justify in an academic project defense.

## Security and access control

- Validate all user input on the server.
- Protect authenticated routes with Flask-Login.
- Enforce role-based access on every relevant route.
- Supported roles are `admin`, `lecturer`, and `student`.
- Check both authentication and authorization before accessing or modifying data.

## Development guidance

- Inspect the existing project and this file before implementing a feature.
- Preserve the existing structure unless a requested feature clearly requires a small change.
- Keep templates server-rendered and use Bootstrap 5 components where appropriate.
- Make only changes required for the requested feature and verify them proportionally.
