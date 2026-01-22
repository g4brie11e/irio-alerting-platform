

# irio-alerting-platform: Complete Design & Implementation Document

## Project Overview

**irio-alerting-platform** is a distributed SaaS alerting system designed to monitor HTTP services through blackbox monitoring. The platform automatically discovers health endpoints, continuously probes them, and sends alerts when incidents are detected based on configurable criteria.

### Project Goals
- **Product Type**: SaaS (Software as a Service)
- **Monitoring Type**: Blackbox HTTP service monitoring
- **Data Monitored**: HTTP response codes (availability) and latency distribution
- **Alert Mechanism**: HTTP POST requests to user-defined endpoints
- **Scalability**: Designed to scale within one cluster
- **Logging**: Structured logs for all contact attempts and admin responses

### Authors & Context
- **Authors**: Gabrielle Ciesla & Nikodem Gapski
- **Course**: IRIO (Distributed Computing Infrastructure Engineering)
- **Supervisor**: Caglar Akyuz
---

### Monitoring Approach: Blackbox Monitoring

#### **What is Blackbox Monitoring?**
Blackbox monitoring is a monitoring strategy that evaluates system health and performance from an external perspective, without access to internal system metrics or code. The monitoring system acts as an end-user would, making HTTP requests to public endpoints and measuring response times, status codes, and availability.

#### **Blackbox vs Whitebox Monitoring**
- **Blackbox**: External HTTP probes, response codes, latency
- **Whitebox**: Internal metrics, CPU usage, memory, custom business metrics

For this SaaS alerting platform, blackbox monitoring was chosen because it provides objective, user-experience-focused monitoring without requiring customers to modify their applications or expose internal metrics.

## Architecture & System Design

### High-Level Architecture

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Web Frontend  │    │   Backend API   │    │     Database    │
│     (React)     │◄──►│     (Flask)     │◄──►│  (PostgreSQL)   │
│                 │    │                 │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         ▼                       ▼                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│  Message Queue  │    │  Distributed    │    │   Scheduler     │
│   (Pub/Sub)     │◄──►│   Components    │◄──►│   (Local)       │
│                 │    │  (Docker)       │    │                 │
└─────────────────┘    └─────────────────┘    └─────────────────┘
                                                       │
                                                       ▼
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   User Services │    │   SUT Server    │    │   Alert Logs    │
│   (HTTP APIs)   │◄──►│   (Testing)     │    │   (Structured)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
```

### Component Breakdown

#### 1. **Frontend (React + Tailwind CSS)**
- **Purpose**: User interface for registration and monitoring
- **Technology**: React 18 with functional components and hooks
- **Styling**: Tailwind CSS for responsive design
- **Features**:
  - User registration form with dynamic incident specification builder
  - User dashboard with real-time health status and timeseries data
  - Auto-refreshing data every second
  - Service discovery validation

#### 2. **Backend API (Flask)**
- **Purpose**: REST API for user management and health monitoring
- **Technology**: Flask with CORS support
- **Endpoints**:
  - `POST /api/register` - User registration with service discovery
  - `GET /api/user/<user_id>` - User profile and health status
  - `GET /api/user/<user_id>/health` - Current health evaluation
  - `DELETE /api/user/<user_id>` - User removal

#### 3. **Database Layer (PostgreSQL)**
- **Purpose**: Persistent storage for configuration and monitoring data
- **Technology**: PostgreSQL with connection pooling
- **Key Tables**:
  - `users` - User configurations and alert state
  - `incidents` - Incident specifications per user
  - `health_endpoints` - Discovered endpoint URLs
  - `rounds` - Probe scheduling rounds
  - `timeseries` - Raw probe data (latency, response codes)
  - `event_log` - Alert delivery history

#### 4. **Message Queue (Google Cloud Pub/Sub)**
- **Purpose**: Asynchronous communication between distributed components
- **Technology**: Google Cloud Pub/Sub with local emulator
- **Topics**:
  - `selector-topic` - Tick messages from scheduler
  - `prober-topic` - Probe job assignments
  - `alerter-topic` - Alert notifications

#### 5. **Distributed Components (Docker)**
- **Selector**: Processes ticks, selects users to probe, creates probe jobs
- **Probers**: Execute HTTP probes, collect latency/response data
- **Alerters**: Evaluate incidents, send alerts to users
- **Web Server**: Flask API container

#### 6. **Scheduler (Local Python)**
- **Purpose**: Generates tick messages to drive the monitoring cycle
- **Technology**: Python script with configurable intervals
- **Function**: Publishes timestamped ticks to selector-topic

#### 7. **System Under Test (SUT)**
- **Purpose**: Mock service for testing the alerting platform
- **Technology**: Flask server with configurable endpoints
- **Features**:
  - Service discovery endpoint
  - Configurable health endpoints (latency, errors, timeouts)
  - Alert receiver endpoint
  - Admin API for runtime configuration

---

## Technology Stack & Design Decisions

### Core Technology Choices

#### **Initial Monitoring Solution Consideration: Prometheus**
- **Initial Idea**: Use Prometheus for monitoring infrastructure
- **Why Not Chosen**: after consulting with our mentor Prometheus is in fact an excellent for whitebox monitoring (internal metrics) but not ideal for blackbox SaaS alerting
  - Requires instrumentation of user applications (not feasible for SaaS)
  - Complex setup for external service monitoring
  - Alerting rules are static, not user-configurable
  - Better suited for infrastructure monitoring than user-facing service health

#### **Programming Language: Python**
- **Choice**: Python 3.8+
- **Rationale**:
  - Excellent async/await support for concurrent HTTP requests and Pub/Sub operations
  - Rich ecosystem of libraries (Flask, asyncpg, google-cloud-pubsub, aiohttp)
  - Strong community support for web services and data processing
  - Great for prototyping and production systems
  - Excellent integration with PostgreSQL and Google Cloud services
  - We both had some experience in Python

#### **Backend Framework: Flask**
- **Choice**: Flask (micro-framework)
- **Rationale**:
  - Lightweight and flexible for API-focused application
  - Good control over async operations
  - Extensive ecosystem for database and Pub/Sub integrations

#### **Frontend Framework: React**
- **Choice**: React with functional components
- **Rationale**:
  - Component-based architecture fits complex forms and dashboards
  - Hooks provide modern state management without classes
  - Large ecosystem and community support
  - Easy integration with existing tooling

#### **Database: PostgreSQL**
- **Choice**: PostgreSQL
- **Why ACID Was Critical for Alerting Platform**:

We focused on ACID compliance to ensure our Alerting Platform remains reliable. This approach guarantees that every notification is processed atomically and saved durably, preventing race conditions even when we have multiple alerts coming in at once. It safeguards our data integrity, ensuring that users never miss critical alerts or deal with duplicates caused by system errors.

- **Rationale**:
  - ACID compliance for transactional data integrity
  - Excellent JSON support for complex incident specifications
  - Robust performance for timeseries data
  - Strong SQL features for analytical queries

#### **Message Queue: Google Pub/Sub**
- **Choice**: Google Cloud Pub/Sub
- **What is Pub/Sub and Why Use It?**
  - **Purpose**: Asynchronous communication between distributed components to enable loose coupling and scalability. In this system it coordinates the monitoring workflow between scheduler → selector → probers → alerters

  - **Key Topics**:
    - `selector-topic`: Tick messages from scheduler to trigger monitoring rounds
    - `prober-topic`: Probe job assignments (user_id + endpoints to monitor)
    - `alerter-topic`: Alert notifications when incidents are detected
  - **Benefits for distributed alerting**:
    - Components can scale independently (multiple probers/alerters)
    - Fault tolerance, if one component fails, messages persist in queue
    - Load balancing, multiple instances of same component can process messages
    - Decoupling, components don't need to know about each other directly

- **Rationale for choosing Google Pub/Sub**:
  - Native integration with planned Google Cloud deployment
  - Excellent scalability and reliability (handles millions of messages)
  - Local emulator available for development
  - Push-based delivery model fits the distributed architecture
  - Managed service reduces operational complexity

#### **Deployment: Docker vs Kubernetes vs Cloud Run**
- **Choice**: Docker with docker-compose for development
- **Rationale**:
  - Containerization ensures consistent environments
  - Easy scaling of distributed components
  - Local development matches production deployment model
  - docker-compose simplifies multi-service orchestration

### Development Tools & Libraries

#### **Python Dependencies**
```python
# Core web framework and async capabilities
# Lightweight WSGI web framework
Flask==2.3.0                    
# Fast PostgreSQL driver with async support
asyncpg==0.29.0                 

# Database connectivity
# PostgreSQL adapter for SQLAlchemy/DB-API
psycopg2-binary==2.9.7       

# Message queue and cloud services
# Google Cloud Pub/Sub client library
google-cloud-pubsub==2.18.0     

# Configuration and logging
# Environment variable management
python-dotenv==1.0.0           
# Structured logging with JSON output
structlog==23.2.0               

# Additional utilities
# Async HTTP client for probes
aiohttp==3.9.0                
# Date/time utilities  
python-dateutil==2.8.2         
```

#### **JavaScript Dependencies**
```json
{
  "react": "^18.2.0",           // UI framework with hooks
  "react-dom": "^18.2.0",       // React DOM rendering
  "axios": "^1.4.0",            // HTTP client for API calls
  "react-scripts": "5.0.1"      // Build and development scripts
}
```
---

## Deployment & Operations

### Development Environment

#### **Local Setup Requirements**
- **PostgreSQL**: Local instance with `alerting_platform` database
- **Python 3.8+**: Virtual environment with dependencies
- **Node.js 16+**: For React frontend development
- **Docker**: For containerized components
- **Google Cloud SDK**: For Pub/Sub emulator

#### **Development Workflow**
```bash
# 1. Database setup
createdb alerting_platform
cd src/backend/utils && python3 init_db.py

# 2. Start Pub/Sub emulator
cd src/backend/utils && python3 manage_pubsub.py start

# 3. Start backend
cd src/backend && python3 app.py

# 4. Start frontend
cd src/frontend && npm install && npm start

# 5. Start SUT for testing
cd src && python3 sut_server.py
```

### Production Deployment

#### **Target Platform: Google Cloud**
- **Compute**: Cloud Run (serverless containers)
- **Database**: Cloud SQL (PostgreSQL)
- **Message Queue**: Cloud Pub/Sub
- **Storage**: Cloud Storage (logs)

#### **Containerization Strategy**
```dockerfile
# Multi-stage build for optimization
FROM python:3.11-slim as builder
COPY requirements.txt .
RUN pip install --user -r requirements.txt

FROM python:3.11-slim
COPY --from=builder /root/.local /root/.local
COPY . .
EXPOSE 8080
CMD ["python3", "app.py"]
```

#### **Scaling Configuration**
- **Selector**: 1 instance (single point of coordination)
- **Probers**: 3 fixed instances (development), auto-scale planned for production (min 3, max 10)
- **Alerters**: 2 fixed instances (development), auto-scale planned for production (min 2, max 5)
- **Web Server**: 1 instance (development), auto-scale planned for production (min 1, max 3)

*Note: Current docker-compose uses fixed replicas for development. Production deployment on Cloud Run would implement horizontal autoscaling based on queue depth and resource usage.*

### Monitoring & Observability

#### **Logging Strategy**
- **Structured Logging**: JSON format with consistent fields
- **Log Levels**: INFO for operations, ERROR for failures
- **Centralized**: Cloud Logging for production
- **Local**: File-based logs with rotation

#### **Health Checks**
- **Container Health**: HTTP endpoints for liveness/readiness
- **Database**: Connection pool monitoring
- **Queue**: Message processing rate monitoring
- **External**: Synthetic probes to own endpoints

---

## Database Design

### Schema Overview

```sql
-- Core user configuration
CREATE TABLE users (
    user_id UUID PRIMARY KEY,
    alert_endpoint TEXT NOT NULL,
    service_discovery_endpoint TEXT NOT NULL,
    probing_frequency_s INTEGER NOT NULL,
    incident_cooldown_s INTEGER NOT NULL,
    timeout_threshold_s INTEGER NOT NULL,
    last_alert_severity INTEGER DEFAULT -1,
    last_alert_round INTEGER DEFAULT 0
);

-- Incident specifications
CREATE TABLE incidents (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(user_id),
    name TEXT NOT NULL,
    severity INTEGER NOT NULL,
    min_affected_instances INTEGER NOT NULL,
    incident_type TEXT NOT NULL,
    sample_size INTEGER NOT NULL,
    percent REAL NOT NULL,
    latency_threshold_ms INTEGER,
    bad_response_codes TEXT
);

-- Discovered health endpoints
CREATE TABLE health_endpoints (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(user_id),
    endpoint_url TEXT NOT NULL
);

-- Probe scheduling rounds
CREATE TABLE rounds (
    id SERIAL PRIMARY KEY,
    round_id INTEGER UNIQUE NOT NULL
);

-- Raw probe data
CREATE TABLE timeseries (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(user_id),
    endpoint_url TEXT NOT NULL,
    round_id INTEGER REFERENCES rounds(round_id),
    latency_ms INTEGER,
    response_code INTEGER,
    timeout BOOLEAN DEFAULT FALSE
);

-- Alert delivery log
CREATE TABLE event_log (
    id SERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(user_id),
    incident_name TEXT NOT NULL,
    severity INTEGER NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## API Design

### Backend API Specification

#### **POST /api/register**
Register a new user with service discovery and incident specifications.

**Request Body:**
```json
{
  "serviceDiscoveryUrl": "https://api.example.com/health/discovery",
  "alertEndpoint": "https://api.example.com/alerts",
  "probingFrequency": 30,
  "incidentCooldown": 300,
  "timeoutThreshold": 10,
  "incidentSpecs": [
    {
      "name": "High Latency",
      "severity": 2,
      "incidentType": "latency",
      "minAffectedInstances": 1,
      "sampleSize": 5,
      "percent": 50,
      "latencyThreshold": 1000
    }
  ]
}
```

**Response:**
```json
{
  "userId": "550e8400-e29b-41d4-a716-446655440000"
}
```

#### **GET /api/user/{user_id}**
Retrieve complete user profile and monitoring data.

**Response:**
```json
{
  "user": {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "alert_endpoint": "https://api.example.com/alerts",
    "probing_frequency_s": 30,
    "incident_cooldown_s": 300
  },
  "endpoints": ["https://api.example.com/health/1"],
  "incidents": [...],
  "timeseries": [...]
}
```

#### **GET /api/user/{user_id}/health**
Evaluate current health status based on recent probe data.

**Response:**
```json
{
  "healthy": false,
  "incidents": [
    {
      "name": "High Latency",
      "severity": 2,
      "description": "50% of endpoints exceed 1000ms latency"
    }
  ]
}
```

### SUT API Specification

#### **GET /service-discovery**
Returns list of health endpoints for service discovery.

**Response:**
```json
{
  "endpoints": [
    "http://localhost:5001/health/0",
    "http://localhost:5001/health/1"
  ],
  "timestamp": "2026-01-22T10:30:00Z"
}
```

#### **GET /health/{endpoint_id}**
Simulated health endpoint with configurable behavior.

**Response (Healthy):**
```json
{
  "status": "healthy",
  "endpoint_id": 0,
  "timestamp": "2026-01-22T10:30:00Z"
}
```

#### **POST /alert**
Receives alerts from the alerting platform.

**Request Body:**
```json
{
  "incident_name": "High Latency",
  "severity": 2,
  "timestamp": "2026-01-22T10:30:00Z"
}
```

#### **Admin Endpoints**
Runtime configuration for testing scenarios:

- `GET /admin/endpoints` - List all endpoints
- `PUT /admin/endpoints/{id}` - Modify endpoint behavior
- `POST /admin/reset` - Reset all endpoints to healthy

---

## Implementation Details

### Distributed Component Architecture

#### **Selector Component**
```python
# Process tick messages and create probe jobs
async def process_tick():
    new_round = await increment_round()
    users_to_probe = await get_users_for_round(new_round)

    for user_id, freq in users_to_probe:
        endpoints = await get_user_endpoints(user_id)
        publish_probe_jobs(new_round, user_id, endpoints)
```

#### **Prober Components**
```python
# Execute HTTP probes and collect metrics
async def execute_probe(endpoint_url, timeout):
    start_time = time.time()
    try:
        response = await aiohttp.get(endpoint_url, timeout=timeout)
        latency = int((time.time() - start_time) * 1000)
        return latency, response.status, False
    except asyncio.TimeoutError:
        latency = timeout * 1000
        return latency, None, True
```

#### **Alerter Components**
```python
# Evaluate incidents and send alerts
async def evaluate_user_incidents(user_id):
    recent_data = await get_recent_timeseries(user_id)
    active_incidents = []

    for incident_spec in user_incidents:
        if evaluate_incident(incident_spec, recent_data):
            active_incidents.append(incident_spec)

    return active_incidents
```

### Incident Detection Logic

#### **Latency-Based Incidents**
```python
def evaluate_latency_incident(spec, data):
    # Filter data for the sample period
    sample = data[-spec['sample_size']:]

    # Calculate percentile latency
    latencies = sorted([d['latency_ms'] for d in sample])
    threshold_index = int(spec['percent'] / 100 * len(latencies))
    actual_latency = latencies[threshold_index]

    return actual_latency > spec['latency_threshold_ms']
```

#### **Response Code Incidents**
```python
def evaluate_code_incident(spec, data):
    sample = data[-spec['sample_size']:]
    bad_codes = set(spec['bad_response_codes'])

    bad_responses = sum(1 for d in sample
                       if d['response_code'] in bad_codes)

    bad_percentage = (bad_responses / len(sample)) * 100
    return bad_percentage >= spec['percent']
```

### Asynchronous Processing

#### **Why Async/Await?**
- **Choice**: asyncio for concurrent message processing
- **Rationale**:
  - Pub/Sub messages can arrive concurrently
  - HTTP probes benefit from async I/O
  - Database operations use connection pooling
  - Prevents blocking operations from affecting throughput

#### **Connection Pooling**
```python
# Database connection pool for concurrent operations
pool = await asyncpg.create_pool(
    host='localhost',
    database='alerting_platform',
    min_size=5,
    max_size=20
)
```
---

## Testing Strategy

### System Under Test (SUT) Design

#### **SUT Architecture**
```python
class SUTServer:
    def __init__(self):
        self.endpoints = {}  # id -> config
        self.alerts_received = []

    def create_endpoint(self, delay=0, error_code=200, timeout=False):
        # Configurable endpoint behavior
        pass

    def receive_alert(self, incident_data):
        # Log alerts for verification
        self.alerts_received.append(incident_data)
```

#### **Testing Scenarios**
1. **Normal Operation**: All endpoints healthy
2. **Latency Incidents**: Simulate network delays
3. **Error Incidents**: Return 5xx status codes
4. **Timeout Incidents**: Delayed responses beyond threshold
5. **Mixed Scenarios**: Combination of failure types

### End-to-End Test Suite

#### **Test Case Structure**
```bash
# 1. Start platform with clean state
./run_system_docker.sh --clean

# 2. Register user with incident specs
curl -X POST $API_URL/api/register -d @test_user.json

# 3. Wait for baseline data collection
sleep 30

# 4. Introduce controlled incidents
curl -X PUT $SUT_URL/admin/endpoints/0 -d '{"delay": 2.0}'

# 5. Verify alert delivery
curl $SUT_URL/alert  # Check received alerts

# 6. Cleanup
./stop_system_docker.sh --full
```

#### **Automated Test Scripts**
- **`end_to_end_test.sh`**: Complete workflow test
- **`src/sut/test_sut.sh`**: SUT server testing utilities

---

## Development Process & Decisions

#### **Directory Structure**
```
irio-alerting-platform/
├── docs/                 # Documentation
├── src/                  # Source code
│   ├── backend/         # Flask API and utilities
│   ├── frontend/        # React application
│   ├── sut/            # System Under Test
│   └── *.sh            # Management scripts
├── archive/             # Historical docs
└── test_*.sh           # Test scripts
```

### Code Quality Decisions

#### **Python Code Style**
- **Choice**: Black formatter with 88-character lines
- **Rationale**:
  - Consistent formatting across team
  - Automated formatting reduces bike-shedding
  - Industry standard for Python projects

#### **JavaScript Code Style**
- **Choice**: ESLint with React recommended rules
- **Rationale**:
  - Catches common React pitfalls
  - Consistent code patterns
  - IDE integration for real-time feedback

### Error Handling Strategy

#### **Backend Error Handling**
```python
@app.errorhandler(500)
def handle_internal_error(error):
    logger.error("internal_error", error=str(error))
    return jsonify({"error": "Internal server error"}), 500

@app.errorhandler(404)
def handle_not_found(error):
    return jsonify({"error": "Endpoint not found"}), 404
```

### Security Considerations

#### **Input Validation**
- URL validation for service discovery and alert endpoints
- JSON schema validation for incident specifications
- Timeout limits to prevent abuse

#### **Data Protection**
- No sensitive data storage (only URLs and configuration)
- UUID user IDs prevent enumeration
- HTTPS-only in production

---

### Future Enhancements

#### **Scalability Improvements**
- Implement horizontal pod autoscaling based on queue depth
- Add circuit breakers for external service calls
- Implement data partitioning for large-scale deployments

#### **Feature Additions**
- Email alert delivery (in addition to HTTP)
- Alert escalation policies
- Historical trend analysis
- Multi-region deployment support

#### **Operational Improvements**
- Add comprehensive monitoring and alerting for the platform itself
- Implement backup and disaster recovery procedures

---

## Conclusion

The **irio-alerting-platform** represents a complete, production-ready implementation of a distributed SaaS alerting system. The project successfully demonstrates:

Engineered a production-ready distributed system using React, Flask, and PostgreSQL, leveraging containerization and message queues to ensure scalability. Established a robust development lifecycle by implementing comprehensive automated test suites and strict observability standards, including advanced error handling and logging, to guarantee seamless deployments.

The architecture choices prioritize **scalability**, **maintainability**, and **testability**, resulting in a robust platform that can monitor HTTP services and deliver timely alerts based on configurable incident specifications.

**Achievements:**
- Complete distributed alerting system
- Production-quality code with comprehensive testing
- Successful end-to-end functionality demonstration
- Scalable architecture ready for cloud deployment
