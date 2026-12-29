# Personal Expense Tracker

A web application for recording income and expenses, setting monthly budgets and
understanding where the money goes. Every user has a private account, amounts are in
Indian rupees, and the whole project starts with one Docker command.

![Dashboard with summary cards and budgets](docs/screenshots/dashboard.jpg)

## Contents

- [Features](#features)
- [Technology](#technology)
- [Screenshots](#screenshots)
- [Installation with Docker](#installation-with-docker)
- [Environment settings](#environment-settings)
- [Database setup](#database-setup)
- [Demo data](#demo-data) and [demo login details](#demo-login-details)
- [Everyday commands](#everyday-commands)
- [Testing](#testing)
- [Security](#security)
- [Troubleshooting](#troubleshooting)
- [Project structure](#project-structure)

## Features

- **Accounts:** registration, login, profile, password change and password reset by email
- **Dashboard:** six summary cards, four charts and budget progress, for today, this
  week, this month, last month, this year or any date range
- **Expenses and income:** add, edit and delete, with search, filters, sorting and pages
- **Categories:** 13 ready-made expense categories, plus your own with an icon and color
- **Budgets:** monthly limits in total or per category, a warning from 80% used and an
  alert above 100%
- **Reports:** daily, weekly, monthly, yearly, by category, income and savings, with CSV
  and Excel downloads
- **Demo data:** one command creates five accounts with a year of invented records
- **Responsive:** works on computers, tablets and phones

## Technology

| Part | Used |
| --- | --- |
| Backend | Python 3.13, Django 5.2 |
| Database | PostgreSQL 17 |
| Pages | Django templates, Bootstrap 5, Bootstrap Icons, Chart.js 4 |
| Files | openpyxl for Excel |
| Running it | Docker, Docker Compose, Gunicorn and WhiteNoise for production |

## Screenshots

All data shown is invented.

| Charts | Expenses |
| --- | --- |
| ![Four charts](docs/screenshots/charts.jpg) | ![Expense list with filters](docs/screenshots/expenses.jpg) |

| Budgets | Reports |
| --- | --- |
| ![Budget progress bars](docs/screenshots/budgets.jpg) | ![Savings report](docs/screenshots/reports.jpg) |

<img src="docs/screenshots/mobile.jpg" alt="Dashboard on a phone" width="260">

## Installation with Docker

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) (or
Docker Engine on Linux). Python and PostgreSQL run inside Docker, so you do not
install them yourself.

Run every command in a terminal opened in this folder, the one that contains
`docker-compose.yml`. In VS Code: **File > Open Folder**, then **Terminal > New
Terminal**. The commands are the same in PowerShell and Linux unless noted.

**1. Download the project** (skip this if you already have the folder)

```bash
git clone https://github.com/12ndeyakshay/personal_expense_tracker.git
```

```bash
cd personal_expense_tracker
```

**2. Check that Docker is running**

```bash
docker info
```

You should see a `Server:` section with no error under it.

**3. Create your `.env` file** (secrets and settings, never committed)

Windows PowerShell:

```powershell
docker run --rm -v "${PWD}:/work" -w /work python:3.13-slim python scripts/create_env.py
```

Linux or macOS:

```bash
python3 scripts/create_env.py
```

**4. Build and start**

```bash
docker compose up --build
```

The first run downloads images and takes longer. It is ready when you see
`Starting development server at http://0.0.0.0:8000/`. That address is the one
inside the container; in your browser open <http://localhost:8000>. If you
changed `WEB_PORT` in `.env`, use that number instead.

**5. Create an account** with "Create an account" on the login page, or load the
[demo data](#demo-data).

## Environment settings

All settings that are secret or differ between computers live in `.env`. Git ignores
that file. After changing it, run `docker compose up -d`.

| Setting | Meaning |
| --- | --- |
| `SECRET_KEY` | Protects logins and forms. Generated for you. |
| `DEBUG` | `True` on your own computer, `False` on a public server |
| `ALLOWED_HOSTS` | Addresses the site answers to, separated by commas |
| `CSRF_TRUSTED_ORIGINS` | For a public server, such as `https://expenses.example.com` |
| `USE_HTTPS` | `True` once a public server has https |
| `EMAIL_...` | Mail server for password resets. Empty means emails go to the log. |
| `POSTGRES_...` | Database name, user and password. The password is generated for you. |
| `DEMO_PASSWORD` | Password of the demo accounts |
| `WEB_PORT` | The port on your computer, normally 8000 |

## Database setup

PostgreSQL runs in its own container, and there is nothing to set up by hand. On the
first start it creates the database from the names in `.env`, and the website then
creates the tables by running its migrations. The data is kept in a Docker volume, so
it survives restarts and `docker compose down`.

| Table | Contents | Belongs to |
| --- | --- | --- |
| User | Login details, with a unique email | - |
| ExpenseCategory | 13 defaults for each new user, plus their own | One user |
| Expense | Money going out | One user |
| IncomeCategory | Salary, Freelancing, Business, Investment, Interest, Other | Shared by all |
| Income | Money coming in | One user |
| Budget | Monthly limit, in total or for one category | One user |

- Amounts are exact decimals above zero, and dates cannot be in the future.
- A category that has expenses can only be deleted after moving them to another one.
- Deleting a user deletes all of that user's records.
- Administrators can see every user's records in `/admin/`, so create administrator
  accounts sparingly.

### How the dashboard counts

- **Total income, expenses and savings** cover the selected period. Savings are
  income minus expenses.
- **Current balance** is all income minus all expenses up to the period's last day.
- **This month's** and **today's expenses** always refer to the current date.
- The expense trend shows days for periods up to 62 days, and months beyond that.
- **Budgets** are those of the period's last month. A budget shows a warning from 80%
  used and an alert above 100%.

## Demo data

Fill the app with invented data for 5 demo users: over 500 expenses, over 100 income
records and monthly budgets, covering the last 12 months. The containers must be
running.

```bash
docker compose exec web python manage.py generate_fake_data
```

Running it again changes nothing. To delete the demo data and create it afresh:

```bash
docker compose exec web python manage.py generate_fake_data --clear
```

`--clear` deletes the five demo accounts and everything saved in them, including
records you added yourself while logged in as a demo user. Real accounts are never
touched: the command recognizes its own accounts by a hidden marker in the database,
not by their name.

### Demo login details

| Username | Password |
| --- | --- |
| `demo_user1`, `demo_user2`, `demo_user3`, `demo_user4`, `demo_user5` | The value of `DEMO_PASSWORD` in your `.env` file |

All names and transactions are invented. The command refuses to run when
`DEBUG=False`, because accounts with a shared password do not belong on a public
server.

## Everyday commands

| Task | Command |
| --- | --- |
| Start, showing logs (stop with Ctrl+C) | `docker compose up` |
| Start in the background | `docker compose up -d` |
| Start after changing `requirements.txt` or `Dockerfile` | `docker compose up --build` |
| See what is running | `docker compose ps` |
| Stop | `docker compose stop` |
| Restart the website | `docker compose restart web` |
| Apply changes made to `.env` | `docker compose up -d` |
| Follow the logs (leave with Ctrl+C) | `docker compose logs -f web` |
| Remove the containers, keep the data | `docker compose down` |

These need the containers to be running:

| Task | Command |
| --- | --- |
| Create migrations after editing a model | `docker compose exec web python manage.py makemigrations` |
| Apply migrations (also happens at startup) | `docker compose exec web python manage.py migrate` |
| Create an administrator for `/admin/` | `docker compose exec web python manage.py createsuperuser` |
| Open the Django shell (leave with `exit()`) | `docker compose exec web python manage.py shell` |
| Run the tests | `docker compose exec web python manage.py test` |

### Password reset emails

During development no real email is sent. After requesting a reset, copy the link
from the log:

```bash
docker compose logs --tail 30 web
```

To send real emails, copy the `EMAIL_...` lines from `.env.example` into `.env`,
fill them in and run `docker compose up -d`.

### Deleting the database

> **Warning:** this permanently deletes every user and every record in the
> database. It cannot be undone.

```bash
docker compose down --volumes
```

## Testing

```bash
docker compose exec web python manage.py test
```

The tests use a separate, temporary database, so your data is not touched. They cover
registration, login and logout, expenses, income, categories, budgets, dashboard
calculations, reports, exports and the demo data command.

Several tests check that one user can never open, change, delete or export another
user's records, whether by editing the address or by submitting somebody else's ID.

To run the tests of one app only:

```bash
docker compose exec web python manage.py test apps.expenses
```

## Security

- Every page requires a login unless it is explicitly marked public.
- Every query starts from the logged-in user, and submitted user IDs are ignored.
- Passwords are hashed by Django, and forms are protected against CSRF.
- Browsers are told not to keep copies of private pages.
- Secrets come from `.env`, and the container does not run as root.

`docker-compose.yml` is meant for development. Before putting the site on the internet:

1. Run the image without the `command` override, so that it uses Gunicorn.
2. Set `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and, with https in place,
   `USE_HTTPS=True`. Generate new secrets.
3. Fill in the `EMAIL_...` settings, so that password resets are really sent.
4. Limit login attempts, for example with the `django-axes` package or in the web
   server in front of the site. The project does not do this itself.
5. Back up the database regularly.

## Troubleshooting

| Message | Cause and fix |
| --- | --- |
| `Cannot connect to the Docker daemon` or `dockerDesktopLinuxEngine ... cannot find the file` | Docker is not running. Open Docker Desktop and wait until it says "Engine running". |
| `no configuration file provided` | The terminal is in the wrong folder. `cd` to the one with `docker-compose.yml`. |
| `Create a .env file first` or `env file ... not found` | Do step 3 of the installation. |
| `port is already allocated` or `address already in use` | Another program uses port 8000. Set `WEB_PORT=8020` in `.env`, start again, and open that port. |
| `password authentication failed` | `.env` changed after the database was created. Restore the old password, or, if the data does not matter, delete the database as shown above. |
| `DEMO_PASSWORD is missing` | Your `.env` is older than this setting. Copy the line from `.env.example` and run `docker compose up -d`. |
| `ModuleNotFoundError` | A package was added. Run `docker compose up --build`. |

## Project structure

```text
personal_expense_tracker/
├── config/              Project settings and main URL list
├── apps/                One folder per feature, each with its own tests
│   ├── core/            Shared fields, forms, views and the demo data command
│   ├── accounts/        Users, login and profile
│   ├── expenses/        Expenses and their categories
│   ├── income/          Income and its categories
│   ├── budgets/         Monthly budgets
│   ├── dashboard/       Summary cards and charts
│   └── reports/         Reports and exports
├── templates/           HTML pages
├── static/              CSS and JavaScript
├── docs/screenshots/    Pictures for this page
├── scripts/             Container startup script and .env generator
├── Dockerfile           How to build the website image
├── docker-compose.yml   Runs the website and PostgreSQL together
├── .env.example         Template for .env
├── requirements.txt     Python packages
└── manage.py            Django's command-line tool
```
