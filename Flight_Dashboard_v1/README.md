# US Airline On-Time Performance

A Flask dashboard for exploring airline performance. It includes an overview, routes and aircraft analysis, and departures and monthly totals.

## 1. Install the dependencies

Open Terminal, go to the `Flight_Dashboard_v1` folder, and run:

```zsh
python3 -m pip install -r requirements.txt cryptography
```

Use the same Python environment to install the dependencies and run the app. PyMySQL uses `cryptography` for MySQL's SHA-2 authentication methods.

## 2. Run the database setup script once

After importing the project tables into `your_database`, open `dashboard_setup.sql` in MySQL Workbench. Connect with a MySQL admin account, then execute the full script. If you imported the tables into another schema, update the script's `USE` and `GRANT` statements and use the same schema name for `DB_NAME` in step 3.

The script creates or updates the `AirportTrafficBalance` view, which counts completed, non-diverted incoming and outgoing flights by airport. It also creates the local `flight_dashboard` account if needed and grants it read access to the database. Set the account password in the script before creating the user. If the account already exists, the script keeps its current password.

## 3. Set the database connection once per Terminal session

Make sure MySQL is running and that `flight_dashboard` has read access to the `your_database` database, including the `AirportTrafficBalance` view. The commands below use the app's defaults of `localhost` and port `3306`.

In that same Terminal tab, run:

```zsh
export DB_NAME=carrier_performance
export DB_USER=flight_dashboard
read -rs 'DB_PASSWORD?MySQL password for flight_dashboard: '
echo
export DB_PASSWORD
```

At the prompt, type the password for the MySQL account `flight_dashboard` and press Enter. Your typing is hidden.

**Repeat this step every time you open a new Terminal session.** These settings are temporary and are cleared when that session ends. You can stop and restart Flask as often as needed in the same tab without entering the settings again.

## 4. Run the dashboard

From the `Flight_Dashboard_v1` folder, run:

```zsh
python3 app.py
```

Open [the dashboard](http://localhost:5001/). Press **Ctrl+C** in Terminal to stop Flask. To restart it in the same tab, run `python3 app.py` again.

## Common connection errors

- **1045 (access denied for user)** means MySQL rejected the login. Run the password prompt in step 3 again with the password for `flight_dashboard`, then restart Flask.
- **1044 (access denied to database)** means the account lacks access to the selected database. Check `DB_NAME` and the account's MySQL grants.
