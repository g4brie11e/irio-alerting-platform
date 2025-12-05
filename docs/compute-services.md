# Alerting Platform – Design Document

A **managed**, cloud-hosted **blackbox alerting system** for monitoring external HTTP services.

## Compute & Platform Considerations

### Compute Comparison (Cloud Run, GKE Autopilot, App Engine)

| Criterion | **Cloud Run** | **GKE Autopilot** | **App Engine** |
|----------|----------------|-------------------|----------------|
| Autoscaling | **Excellent** | Excellent | Good |
| Scheduled Jobs | Via Cloud Scheduler | Native CronJobs | Built-in Cron |
| Operational Overhead | **Zero-ops** | Medium | Low |
| Runtime Flexibility | **Any (Docker)** | **Any (Docker)** | Limited (Std), Any (Flex) |
| Concurrency | High (up to 1000) | High | Medium |
| Cost Efficiency | **Very good** | Medium | Medium / Poor (Flex) |
| Networking | Simple | Full VPC control | Simple |
| Best Fit | Event-driven workloads | Kubernetes workflows | Simple apps |

### Compute Decision
**Chosen:** **Cloud Run**

Reasons:
- minimal maintenance  
- excellent autoscaling for probe workers  
- container-based (use any language)  
- native Pub/Sub integration  
- best price/performance balance  

**GKE Autopilot** is optional if Kubernetes features are desired.  
**App Engine** works but is less flexible.

## Runtime Language Choice

### Best default: **Go**
### But: Cloud Run supports **ANY language**
Since everything runs in Docker:
Python, Node, Rust, Java, C#, PHP, Ruby, etc. all work  
No vendor runtime lock-in  

I could not find a compute service that supports Rust natively. To use Rust, we must package the application as a Docker container.

## System Components

### Probe Scheduling
- periodic schedule  
- Cloud Scheduler → Pub/Sub  
- dispatches probe jobs to workers

### Probe Worker 
- makes HTTP GET requests  
- captures availability + latency histogram  
- logs results  
- publishes `PROBE_RESULT`

### Alert Evaluator
- consumes probe results  
- detects outages or latency anomalies  
- emits `ALERT_TRIGGERED`

### Notification Service
- receives `ALERT_TRIGGERED` events  
- sends primary admin email  
- waits for acknowledgement  
- escalates to secondary on timeout  
- writes audit logs

### Configuration API
- CRUD endpoints  
- CRUD administrators  
- dynamic config refresh  

### Storage 
Stores:
- monitored service configs  
- admin contacts  
- alert thresholds  
- summarized probe history  
- audit logs

### Self-Monitoring
Monitors:
- worker failure rate  
- Pub/Sub backlog  
- API 5xx errors  
- scheduler irregularities  

Open source idea : 

| Composant Système  | Solution Open Source        | Rôle & Avantage                                                                                     |
|--------------------|-----------------------------|------------------------------------------------------------------------------------------------------|
| Probe Scheduling   | Asynq (Go + Redis)          | Remplace Cloud Scheduler/PubSub. Gère la planification périodique et la file d'attente résiliente. |
| Probe Worker       | go-resty (Lib Go)           | Remplace le client HTTP standard. Capture nativement les temps DNS, TCP, TLS.                       |
| Storage            | TimescaleDB (PostgreSQL)    | Base unique. Stocke la config (SQL relationnel) ET l'historique des sondes (Time-series).          |
| Alert Logic        | GoAlert                     | Moteur complet d'astreinte : gère les rotations, l'escalade, et l'acquittement.                    |
| Notification Send  | Apprise                     | Connecteur universel. Envoie vers Slack, Discord, SMS, Email sans coder chaque API.                 |




