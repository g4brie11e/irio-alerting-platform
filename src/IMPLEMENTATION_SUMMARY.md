# Project Implementation Summary

## Overview
This is a distributed alerting platform that monitors health endpoints across services and sends alerts when incidents occur. The implementation includes a fully functional web UI, backend API, and a System Under Test (SUT) for testing.

## Tech Stack
- **Backend**: Python with Flask
- **Frontend**: React with Tailwind CSS
- **Database**: PostgreSQL (local instance)
- **Message Queue**: Google Cloud Pub/Sub Emulator
- **Testing**: SUT Server (Flask) for simulating user services

## What Has Been Implemented

### Backend (Flask) - `/src/backend/`
- **app.py**: Main Flask application with the following endpoints:
  - `POST /api/register`: Register a new user with service discovery
  - `GET /api/user/<user_id>`: Get user profile and current status
  - `DELETE /api/user/<user_id>`: Remove a user from the platform
  - Database connection to PostgreSQL for storing user configurations and probe data

- **init_db.py**: Database initialization script that creates all necessary tables:
  - `users`: User configuration and last alert info
  - `incidents`: Incident specifications for each user
  - `health_endpoints`: Health endpoint URLs for service discovery
  - `rounds`: Round tracking for probe scheduling
  - `timeseries`: Collected probe data with latency and response codes
  - `event_log`: Log of all alerts sent to users

- **requirements.txt**: Python dependencies including Flask, PostgreSQL connector, and Pub/Sub library

### Frontend (React) - `/src/frontend/`
- **src/App.js**: Main app component with tab navigation between registration and user query
- **src/components/RegistrationForm.js**: Form for registering new users with:
  - Service discovery URL
  - Alert endpoint configuration
  - Dynamic incident specification builder
  - Probing frequency and cooldown settings
  - Service discovery validation
  - User ID generation and display

- **src/components/UserDashboard.js**: Dashboard showing:
  - User profile and configuration
  - List of discovered health endpoints
  - Incident specifications
  - Real-time timeseries data grid with probe results
  - User deletion functionality
  - Auto-refreshing data every second

- **public/index.html**: HTML entry point
- **Tailwind CSS**: Responsive styling with pre-configured configuration

### System Under Test (SUT) - `/src/`
- **sut_server.py**: Complete mock service that simulates a user's infrastructure:
  - **Service Discovery Endpoint** (`/service-discovery`): Returns list of health endpoints
  - **Health Endpoints** (`/health/<id>`): Configurable endpoints that simulate various behaviors
  - **Alert Endpoint** (`/alert`): Receives alerts from the alerting platform
  - **Admin API** (`/admin/*`): Modify endpoint behavior for testing
  - Supports: simulating delays, error codes (5xx), and timeouts
  - Dynamically create/update/delete health endpoints

- **SUT_README.md**: Comprehensive documentation including:
  - Quick start guide
  - Complete API documentation
  - Testing scenarios (high latency, errors, timeouts)
  - Usage examples with curl commands

- **test_sut.sh**: Bash helper script for quick testing:
  - `./test_sut.sh high-latency` - Trigger latency issues
  - `./test_sut.sh errors` - Trigger 503 errors
  - `./test_sut.sh timeouts` - Trigger timeouts
  - `./test_sut.sh reset` - Reset to healthy state

## How to Use

### 1. Start the alerting platform
```bash
# Terminal 1: Backend
cd src/backend
export PUBSUB_EMULATOR_HOST=localhost:8085
python3 app.py

# Terminal 2: Frontend
cd src/frontend
npm install
npm start
```

### 2. Start the SUT (System Under Test)
```bash
# Terminal 3: SUT Server
cd src
python3 sut_server.py
```

### 3. Register a user in the web UI
- Go to http://localhost:3000
- Click "Register new user"
- Service Discovery URL: `http://localhost:5001/service-discovery`
- Alert Endpoint: `http://localhost:5001/alert`
- Add incident specifications
- Submit and note the User ID

### 4. Test scenarios using the SUT
```bash
# Trigger high latency (adds 2s delay)
./test_sut.sh high-latency

# Trigger 503 errors
./test_sut.sh errors

# Trigger timeouts
./test_sut.sh timeouts

# Reset to healthy state
./test_sut.sh reset
```

### 5. Observe the alerts
- Watch the dashboard in the browser for probe results
- Check the SUT server logs for alert notifications
- See user profile and timeseries data updates

## Current Implementation Status

✅ **Completed:**
- Web UI (React) with registration and dashboard
- Backend API (Flask) with user management and service discovery
- Database schema and initialization scripts
- SUT server with configurable health endpoints
- Testing infrastructure and helpers

⚠️ **Not Fully Implemented (Optional for SUT testing):**
- Distributed system components (Selector, Prober, Alerter, Scheduler)
- Google Cloud deployment configuration
- Real incident detection and alert triggering
- Pub/Sub integration

## Testing the System

The SUT server allows you to test the entire platform without implementing the distributed components:

1. **Simulate user services** with the SUT (health endpoints, service discovery)
2. **Register in the platform** with your SUT endpoints
3. **Modify endpoint behavior** to trigger incidents
4. **Observe the system** (note: without Prober/Alerter, incidents won't be auto-detected)

This provides a complete manual testing environment for the web UI and backend API.

## Files Generated

- `/src/sut_server.py` - SUT server implementation
- `/src/SUT_README.md` - SUT documentation
- `/test_sut.sh` - Testing helper script
