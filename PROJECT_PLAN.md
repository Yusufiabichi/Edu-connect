# EduConnect Project Plan

## 1. Design summary

EduConnect will be a single Flask application for Computer Science students, lecturers, and administrators. It will use server-rendered Jinja2 pages, SQLite, SQLAlchemy, Flask-Login, and Bootstrap 5. The application will be divided into small Flask blueprints for clarity, while remaining a monolith with one database and one deployment unit.

The design deliberately avoids APIs, background workers, WebSockets, and complex integrations. Each feature uses ordinary HTML forms, Flask routes, SQLAlchemy queries, and Bootstrap pages.

## 2. Proposed project structure

```text
Edu-connect/
├── AGENTS.md
├── PROJECT_PLAN.md
├── requirements.txt
├── run.py                         # Starts the development server
├── config.py                       # Secret key and SQLite configuration
├── app/
│   ├── __init__.py                 # Application factory; extensions and blueprints
│   ├── extensions.py               # db and login_manager instances
│   ├── models.py                   # All SQLAlchemy models for the MVP
│   ├── decorators.py               # role_required() authorization decorator
│   ├── auth/
│   │   ├── __init__.py
│   │   └── routes.py               # Login, logout, and password change
│   ├── main/
│   │   ├── __init__.py
│   │   └── routes.py               # Home page and role-aware dashboard redirect
│   ├── student/
│   │   ├── __init__.py
│   │   └── routes.py               # Student dashboard and progress
│   ├── lecturer/
│   │   ├── __init__.py
│   │   └── routes.py               # Lecturer dashboard and grading
│   ├── admin/
│   │   ├── __init__.py
│   │   └── routes.py               # Admin dashboard and basic user/course management
│   ├── courses/
│   │   ├── __init__.py
│   │   └── routes.py               # Course, enrollment, announcements, assignments
│   ├── forum/
│   │   ├── __init__.py
│   │   └── routes.py               # Discussion posts and comments
│   ├── messages/
│   │   ├── __init__.py
│   │   └── routes.py               # Inbox, sent messages, and compose form
│   ├── templates/
│   │   ├── base.html
│   │   ├── partials/
│   │   ├── auth/
│   │   ├── main/
│   │   ├── student/
│   │   ├── lecturer/
│   │   ├── admin/
│   │   ├── courses/
│   │   ├── forum/
│   │   ├── messages/
│   │   └── errors/
│   └── static/
│       ├── css/style.css
│       └── js/main.js              # Optional, small UI-only enhancements
├── instance/
│   └── educonnect.db               # Local SQLite database; not committed
└── tests/                          # Optional later: focused route/model tests
```

`models.py` keeps the small MVP easy to navigate. If it becomes difficult to read later, models may be split by feature without changing the database design.

## 3. Database model plan

All primary keys use integer `id` values. Timestamps use UTC `DateTime` values. The `User` model is the Flask-Login user model.

| Model | Main fields | Purpose and relationships |
|---|---|---|
| `User` | `id`, `full_name`, `email` (unique), `password_hash`, `role`, `is_active`, `created_at` | One account per person. `role` is `admin`, `lecturer`, or `student`. Lecturers own courses, announcements, assignments, forum posts, and sent messages. Students create submissions, comments, and receive messages. |
| `Course` | `id`, `code` (unique), `title`, `description`, `lecturer_id`, `created_at` | A course belongs to one lecturer. It has enrollments, announcements, assignments, and discussion posts. |
| `Enrollment` | `id`, `student_id`, `course_id`, `enrolled_at` | Joins students to courses. Enforce one enrollment per student/course pair. |
| `Announcement` | `id`, `title`, `body`, `course_id`, `author_id`, `created_at` | Course-wide message posted by the assigned lecturer (or admin where permitted). |
| `Assignment` | `id`, `title`, `instructions`, `due_date`, `course_id`, `created_by_id`, `created_at` | Work issued for one course. A student has at most one submission per assignment. |
| `Submission` | `id`, `assignment_id`, `student_id`, `content`, `submitted_at`, `score`, `feedback`, `graded_at`, `graded_by_id` | Text-based MVP submission and its grading record. Enforce one submission per student/assignment. A nullable `score` means ungraded. |
| `DiscussionPost` | `id`, `title`, `body`, `course_id`, `author_id`, `created_at` | A top-level course forum discussion. |
| `DiscussionComment` | `id`, `body`, `post_id`, `author_id`, `created_at` | A single-level comment under a discussion post. No nested replies for the MVP. |
| `Message` | `id`, `sender_id`, `recipient_id`, `subject`, `body`, `sent_at`, `read_at` | Basic direct messages. A null `read_at` indicates an unread message. |

### Progress tracking

No separate progress table is required for the MVP. A student's progress for a course is calculated from existing records:

- enrolled course count;
- assignment count for each enrolled course;
- submitted assignment count;
- graded assignment count;
- average of non-null submission scores; and
- pending assignments, determined from missing submissions and due dates.

This is simpler, avoids duplicated data, and gives the student dashboard a useful academic-progress summary. A separate table should only be added later if the project needs manually entered grades or attendance.

## 4. Route and module plan

Routes return Jinja2 templates and use standard GET/POST forms. Mutating operations validate input, check authorization, commit through SQLAlchemy, flash a result message, and redirect.

| Blueprint | Representative routes | Access |
|---|---|---|
| `main` | `GET /`, `GET /dashboard` | Public home; authenticated users are redirected to their own dashboard. |
| `auth` | `GET, POST /login`, `POST /logout`, `GET, POST /change-password` | Login is public; logout and password change require login. Public registration is omitted; admins create accounts. |
| `student` | `GET /student/dashboard`, `GET /student/progress` | Student only. Shows enrolled courses, announcements, assignments, submissions, and calculated progress. |
| `lecturer` | `GET /lecturer/dashboard`, `GET /lecturer/assignments/<id>/submissions`, `GET, POST /lecturer/submissions/<id>/grade` | Lecturer only. Shows owned courses, assignment activity, and grading pages. |
| `admin` | `GET /admin/dashboard`, `GET, POST /admin/users/new`, `GET, POST /admin/users/<id>/edit`, `GET, POST /admin/courses/new`, `GET, POST /admin/courses/<id>/enrollments` | Admin only. Provides basic user, course, and enrollment management. |
| `courses` | `GET /courses`, `GET /courses/<id>`, `GET, POST /courses/<id>/announcements/new`, `GET, POST /courses/<id>/assignments/new`, `GET, POST /assignments/<id>/submit` | Course list/detail for authenticated users with membership checks. Creation is the course lecturer or admin; submission is enrolled student only. |
| `forum` | `GET /courses/<id>/discussions`, `GET, POST /courses/<id>/discussions/new`, `GET, POST /discussions/<id>/comments/new` | Enrolled students, assigned lecturer, and admins. Authors may edit/delete their own content only if that small CRUD addition is needed later. |
| `messages` | `GET /messages/inbox`, `GET /messages/sent`, `GET, POST /messages/compose`, `POST /messages/<id>/read` | Authenticated users. Users can only read their own sent or received messages. |

### Ownership checks

In addition to role checks, routes must perform simple object-level checks:

- Students can only view courses in which they are enrolled and only submit/view their own submissions.
- Lecturers can only manage courses assigned to them, and grade submissions for assignments in those courses.
- Users can only view messages where they are sender or recipient.
- Admins can manage users, courses, and enrollments.

## 5. Template structure

`base.html` contains the Bootstrap 5 layout, navigation, flash messages, and a content block. A navigation partial displays links based on `current_user.role`.

```text
templates/
├── base.html
├── partials/
│   ├── _navbar.html
│   ├── _flash_messages.html
│   └── _form_errors.html
├── auth/
│   ├── login.html
│   └── change_password.html
├── main/
│   └── index.html
├── student/
│   ├── dashboard.html
│   └── progress.html
├── lecturer/
│   ├── dashboard.html
│   ├── submissions.html
│   └── grade_submission.html
├── admin/
│   ├── dashboard.html
│   ├── users.html
│   ├── user_form.html
│   ├── courses.html
│   └── enrollments.html
├── courses/
│   ├── list.html
│   ├── detail.html
│   ├── announcement_form.html
│   ├── assignment_form.html
│   └── submission_form.html
├── forum/
│   ├── discussions.html
│   ├── discussion_form.html
│   └── discussion_detail.html
├── messages/
│   ├── inbox.html
│   ├── sent.html
│   ├── compose.html
│   └── detail.html
└── errors/
    ├── 403.html
    └── 404.html
```

Templates should use Bootstrap cards, tables, badges, forms, alerts, and responsive layout utilities. JavaScript is not required for the core application.

## 6. Authentication and authorization approach

1. The admin creates initial user accounts. There is no public signup flow for the MVP.
2. On login, Flask looks up the user by email and verifies the submitted password with `check_password_hash`.
3. Passwords are stored only through `generate_password_hash` in `User.password_hash`.
4. Flask-Login manages the logged-in session using `login_user`, `current_user`, `logout_user`, and `@login_required`.
5. A small `@role_required(*roles)` decorator checks `current_user.role`. Unauthorized users receive a 403 page (or a flashed message and redirect, chosen consistently during implementation).
6. Route handlers also check ownership and course membership before querying or changing protected records.
7. Forms validate required fields, string lengths, email uniqueness, valid role values, due dates, numeric score ranges, and relationship IDs.

## 7. Basic asynchronous messaging approach

Messaging is asynchronous in the user-facing sense: a sender creates a message now and the recipient reads it later from the inbox. This needs no real-time infrastructure.

- The compose form saves a `Message` record.
- The inbox lists messages addressed to the current user, newest first.
- Opening a received message sets `read_at` if it is currently null.
- The navigation may display an unread count calculated with a simple database query.
- Users refresh the page to see new messages; polling and WebSockets are out of scope.

## 8. Suggested implementation order

1. App setup, configuration, extensions, `User`, login/logout, role decorator, and base template.
2. Admin user/course/enrollment CRUD.
3. Student and lecturer dashboards plus course detail pages.
4. Announcements and assignments.
5. Student submissions and lecturer grading.
6. Forum posts and comments.
7. Direct messaging and calculated student progress.

This order ensures the prerequisite user, role, course, and enrollment data exists before dependent features are built.
