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
- sends HTTP requests to health endpoints  
- captures availability + latency histogram  
- logs results  
- publishes `PROBE_RESULT`

### Alert Evaluator
- consumes probe results ([consuming in pub/sub model](https://docs.cloud.google.com/pubsub/docs/exactly-once-delivery))
- puts the results to the db
- detects outages or latency anomalies from latest data  
- emits `ALERT_TRIGGERED`

### Notification Service
- consumes `ALERT_TRIGGERED` events  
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


## Feedback & ideas

General:
- Cloud Run seems like a good choice for the project (it allows [autoscaling](https://docs.cloud.google.com/run/docs/about-instance-autoscaling) and integrates with [*some storage?*](https://docs.cloud.google.com/python/docs/reference/storage/latest) - so maybe kubernetes isn't necessary afterall)
- the pub/sub model seems really cool - it'll solve many synchronisation issues which I'd previously thought would require a database
- in terms of programming languages - please don't choose Go xd (we have no experience in it which will make working with it painful); I'm good with Python for example

Open source ideas:
- go-resty seems overcomplicated for our purpose (we really don't need to check anything beyond HTTP latency/codes).
- TimescaleDB looks interesting but will require setting up (no idea how difficult that is **NOR whether it'd be possible to integrate it with an app deployed with Google Cloud Run**)
- Asynq looks like it solves many of our problems BUT isn't Redis like a paid service? How are we supposed to use it?
- integration with something like GoAlert is imo out of scope of this project (can it even be deployed in a distributed manner?)
- as discussed in the last meeting, we won't *actually* implement sending of notifications, so Apprise is **cool for the design doc**, but let's stay clear of it in the actual implementation for simplicity