# DevQuest

### Video Demo

## Description

DevQuest is a personal game-development planner built with Python, Flask, SQLite, HTML, CSS and JavaScript. It gives developers a place to turn large game ideas into smaller projects, milestones and tasks. The application organises information entered by the user and provides a structured workspace for managing development progress.

The main dashboard provides an overview of the user's active projects. It displays project counts, open and completed tasks, tasks currently in progress and overall completion percentages. Project cards contain descriptions, target dates and progress bars. Upcoming deadlines and recently added tasks help users identify what needs attention.

Each project has a task board with three columns: To Do, In Progress and Done. Task cards display their title, description, priority, due date and milestone. Users can move tasks between columns using drag-and-drop functionality, a status menu or the Move button.

Tasks can be created, edited, moved between projects and deleted. Each task can have a description, status, priority, optional deadline and optional milestone. Milestones help divide larger projects into smaller development goals and make it easier to track progress.

The All Tasks page provides search and filtering options for projects, statuses and priorities. Users can also export tasks as CSV files, either for an individual project or for their complete workspace.

DevQuest uses account-based access to keep each user's projects and tasks separate. Passwords are stored as hashes, and application routes check ownership before allowing access to project information or making changes.

## Features

* User registration and login.
* Personal project dashboard.
* Project creation and editing.
* Project archiving.
* Task management with To Do, In Progress and Done statuses.
* Task priorities and deadlines.
* Project milestones.
* Drag-and-drop task movement.
* Search and filtering.
* CSV export.
* Password hashing.
* Account-level data protection.
* CSRF protection for POST requests.
* Responsive interface.

## Technology Stack

* **Python** — Application logic.
* **Flask** — Web application framework.
* **SQLite** — Database.
* **HTML** — Page structure.
* **CSS** — Styling and responsive layout.
* **JavaScript** — Interactive functionality.
* **Jinja** — Server-side HTML templates.
* **Werkzeug** — Password hashing and Flask utilities.

## Project Structure

```text
project/
│
├── app.py
├── schema.sql
├── requirements.txt
├── README.md
├── DEMO\_GUIDE.md
├── START\_HERE.md
├── VERIFICATION.json
├── .gitignore
│
├── static/
│   ├── app.js
│   ├── styles.css
│   └── icon.svg
│
├── templates/
│   ├── \_project\_cards.html
│   ├── auth.html
│   ├── base.html
│   ├── board.html
│   ├── dashboard.html
│   ├── error.html
│   ├── milestone\_form.html
│   ├── project\_form.html
│   ├── projects.html
│   ├── task\_form.html
│   └── tasks.html
│
└── tests/
    └── test\_app.py
```

## Important Files

* **app.py:** Contains the Flask application, routes, authentication, validation and application logic.
* **schema.sql:** Defines the SQLite database tables and relationships.
* **requirements.txt:** Lists the Python dependencies required to run the application.
* **app.js:** Handles interactive features such as drag-and-drop task movement and other interface interactions.
* **styles.css:** Contains the application's styling, layout and responsive design.
* **icon.svg:** Provides the application's icon.
* **templates/:** Contains the HTML templates used to display the different pages.
* **tests/test\_app.py:** Contains automated tests for the application's functionality and security.

## Installation and Setup

Open the project directory in your development environment and install the required dependencies:

```bash
python -m pip install -r requirements.txt
```

## Running the Application

Start the Flask development server:

```bash
flask --app app run
```

Open the local development address displayed in the terminal. In GitHub Codespaces, you can also access the application through the Ports tab using port 5000.

## Demo Account

DevQuest includes an optional demo-data command:

```bash
flask --app app seed-demo
```

Alternatively, users can register a new account and create their own projects and tasks.

## Database

DevQuest uses SQLite to store application data.

The database contains four main tables:

* **Users:** Stores account information and password hashes.
* **Projects:** Stores each user's projects and their details.
* **Milestones:** Stores development milestones associated with projects.
* **Tasks:** Stores individual tasks, their status, priority and deadlines.

Foreign keys and ownership checks help maintain relationships between records and keep users' data separate.

## Testing

Run the automated tests using:

```bash
python -m unittest discover -s tests -v
```

The test suite covers authentication, duplicate usernames, CSRF protection, account isolation, task and milestone relationships, validation, filtering, archiving, CSV output, persistence and deletion behaviour.

The test suite was previously executed successfully, with all 14 tests passing.

## Security

DevQuest includes several security measures:

* Passwords are stored as hashes rather than plain text.
* Usernames are checked for case-insensitive uniqueness.
* Project and task routes verify ownership.
* CSRF tokens are required for POST requests.
* Destructive operations use POST requests.
* SQL queries use parameter binding.
* Jinja templates provide HTML escaping.
* CSV exports neutralise common spreadsheet formula prefixes.

The application is designed for local development and demonstration.



## Future Improvements

Possible future improvements include:

* Shared project workspaces.
* Team collaboration.
* Email verification and account recovery.
* Production deployment.
* Additional project analytics.
* More customisable dashboard layouts.

\---

**DevQuest — Plan. Build. Track. Achieve.**

