

# PostgreSQL Database Connection Documentation

## Docker Desktop + DBeaver

**Project:** Armstrong\
**Database:** PostgreSQL\
**Database Management Tool:** DBeaver\
**Container Platform:** Docker Desktop

---

## 1\. Overview

This documentation explains how to connect a PostgreSQL database running inside Docker Desktop to DBeaver.

DBeaver is used to manage, inspect, and execute SQL queries against the PostgreSQL database.

The connection allows developers to:

- View existing database tables.
- Inspect database structures.
- Execute SQL queries.
- View and manage database records.
- Monitor database information.

**Important:** DBeaver acts as a database management client. It does not replace the application's existing database connection or authentication system.

## 2\. Technology Used

| Technology | Purpose |
| --- | --- |
| PostgreSQL 17 | Database server |
| Docker Desktop | Runs PostgreSQL container |
| DBeaver | Database management interface |
| `.env` | Stores database configuration |
| PostgreSQL connection URL | Connects application to database |



## 3\. Database Connection Configuration

The PostgreSQL connection URL follows this format:

env

```env
DATABASE_URL="postgresql://USERNAME:PASSWORD@HOST:PORT/DATABASE"
```

### configuration

env

```env
DATABASE_URL="postgresql://admin:123123@localhost:5432/armstrong"
```

### Explanation

| Component | Example | Description |
| --- | --- | --- |
| Protocol | postgresql:// | PostgreSQL database protocol |
| Username | admin | Database username |
| Password | 123123 | Database password |
| Host | localhost | Local computer |
| Port | 5432 | PostgreSQL port |
| Database | armstrong | Database name |


## 4\. Connecting PostgreSQL to DBeaver

### Step 1: Open Docker Desktop

1. Launch Docker Desktop.
2. Navigate to Containers.
3. Locate the PostgreSQL container.
4. Confirm that its status is Running.
5. Verify the port mapping.

Expected port mapping:

text

```text
5432:5432
```

### Step 2: Open DBeaver

1. Launch DBeaver.
2. Navigate to Database.
3. Select New Database Connection.
4. Choose PostgreSQL.
5. Click Next.

### Step 3: Enter connection details

Use the following example:

| DBeaver Field | Value |
| --- | --- |
| Host | localhost |
| Port | 5432 |
| Database | armstrong |
| Username | admin  |
| Password | 123123 |


### Step 4: Test connection

1. Click Test Connection.
2. If prompted, download the PostgreSQL driver.
3. Wait for the connection test.
4. Confirm that the connection succeeds.
5. Click Finish.

The PostgreSQL database should now appear in the DBeaver Database Navigator.

## 5\. Verifying the Database Connection

After connecting, execute this read-only SQL query:

sql

```sql
SELECT
    current_database() AS database_name,
    current_user AS connected_user,
    version() AS postgres_version;
```

This verifies:

- The database name.
- The connected database user.
- The PostgreSQL server version.

This query does not modify database records or tables.

## 6\. Database Safety and Authentication Protection

Since the Armstrong project is already under development, protecting existing functionality is important.

The following precautions must be followed.

### Authentication protection

- Do not modify existing login and registration logic.
- Do not change password hashing configurations.
- Do not delete authentication-related tables.
- Do not modify existing user records.
- Do not change authentication tokens or session configurations.

### Database protection

- Do not drop existing tables or databases.
- Do not recreate the database unnecessarily.
- Do not run unverified SQL scripts.
- Do not change existing database credentials without a reason.
- Back up the database before structural changes.
- Avoid running migrations just to test a connection.

### Environment configuration protection

Keep the application's existing `.env` configuration unchanged unless a deliberate configuration update is required.

Do not expose:

- Database passwords.
- Authentication secrets.
- API keys.
- Session secrets.
- Private environment variables.

## 7\. Understanding the Connection Architecture

The connection architecture is:

text

```text
          ARMSTRONG PROJECT
                  |
                  |
             Application
                  |
                  |
           DATABASE_URL
                  |
                  |
          PostgreSQL Server
                  |
                  |
           Docker Desktop
                  |
                  |
          PostgreSQL 17
                  |
                  |
             Database
              armstrong
                  |
                  |
               DBeaver
```

DBeaver connects independently to the PostgreSQL server through the exposed host port.

The application continues using its own existing database configuration.

DBeaver does not need to replace the application's authentication system.

## 8\. Troubleshooting

| Problem | Possible solution |
| --- | --- |
| Connection refused | Confirm the Docker container is running |
| Password authentication failed | Verify the PostgreSQL username and password |
| Database does not exist | Verify the database name |
| Port connection failed | Check Docker port mapping |
| PostgreSQL driver missing | Download the PostgreSQL driver in DBeaver |
| Connection timeout | Check Docker status and local network configuration |

**Important:** If a connection fails, investigate the connection settings before changing the project's database configuration.

## 9\. Final Checklist

- [ ] PostgreSQL 17 image downloaded.
- [ ] PostgreSQL Docker container created.
- [ ] PostgreSQL container running.
- [ ] Host port mapping verified.
- [ ] DBeaver PostgreSQL driver installed.
- [ ] DBeaver connection configured.
- [ ] Connection test successful.
- [ ] Database name verified.
- [ ] Existing application configuration preserved.
- [ ] Authentication system left unchanged.

**After it authenticates:**  the tables can be seen as below

```File path
PostgreSQL@localhost/armstrong/Schemas/Tables
```
