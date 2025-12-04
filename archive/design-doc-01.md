# Alerting Platform

# **Idea 1 (Implementation from scratch)**

A **blackbox** alerting system for monitoring HTTP services, hosted in the cloud.

## Project goals

Product type: **SaaS**, deployed in Google Cloud  
Monitored services: **HTTP** servers (GET requests)  
Monitoring type: **blackbox**  
Monitored data: HTTP **codes**, **latency** distribution  
Alert type: **email**  
Expected admin action: **email reply**  
Scalability: solution **fully scalable** within **one cluster** (no mechanism for not duplicating alerts if solution replicated on different clusters)  
Logs: collected for every tracked service (all **contact attempts** and **admin responses**); can be extracted using internal API

## Configuration

Can be added/modified through calls to internal API (no client auth layer or client profiles).

```
service:
  id
  http_address
  sampling_frequency
  
  incidents:		# list of tracked incidents; if multiple incidents
			# happen simultanuously, separate alerts are sent
			# for each one of them
    - description	# included in the alert message
      severity	# severity of the incident, customizes the alert
			# message
      time_window	# time window for tracking aggregated metrics
# (as number of samples)
      cooldown 	# cooldown on alerting for this incident
# after it occured
      admin_1_email	# admin 1 gets notified first
      admin_2_email	# admin 2 gets notified if admin 1 doesn't respond
			# within a specified time period
      admin_1_allowed_response_time	# time period for admin 1
# to respond to alert

      conditions:	# set of conditions required to trigger an alert
			# (all must be true for the current time frame)
        - metrics_kind	# kind of tracked metrics (http_code|latency_dist)
          percentile	# which percentile of metrics the bounds refer to

          # for latency:
          longer_than	# smallest offending latency
          shorter_than	# largest offending latency
          # for http codes:
          ranges:	# list of offending HTTP code ranges
            low
            high
```

## Technologies

- Google Cloud  
- Kubernetes  
- Docker  
- Go?

## Architecture ideas

- all synchronisation done through the etcd database (by consuming and producing entries) – the running pods themselves are stateless  
- ticking clock entry (updated each second by the first *clocker* pod to consume the previous entry)  
- recent metrics table (metrics grouped by service, stamped by time)  
- task pool table (each task may be annotated with planned time of execution)  
- *task executor* pods consume tasks from the pool table once the clock matches planned time of execution  
- task examples: collect one metrics entry for a given HTTP service, aggregate N most recent metrics and check incident conditions, cooldown after incident, etc.

# **Idea 2 (Prometheus)**

A cloud-hosted blackbox monitoring and alerting system for HTTP services, built on [Prometheus](https://prometheus.io/), Blackbox Exporter, and Alertmanager. The advantage of this is: open source and there is a lot of documentation about it. But we have to create the API, so not sure if it is the best choice for this project. 

**Product type:** SaaS-style service deployed on Google Cloud, based on Kubernetes  
**Monitored services:** HTTP/HTTPS endpoints (GET requests)  
**The sending alerts** : managed by prometheus

The way of alerting : 

* Prometheus scrapes **Blackbox Exporter** for each configured endpoint.  
* Raw metrics such as `probe_success`, `probe_http_status_code`, `probe_duration_seconds` and `probe_ssl_earliest_cert_expiry` are stored in the TSDB.  
* Custom per-service alerting rules evaluate conditions using PromQL.  
* Alertmanager handles:  
  * grouping  
  * deduplication  
  * email routing  
  * escalation chains based on severity or labels

Example escalation pattern (handled through Alertmanager routes):

* `severity=critical` → send immediately to primary email  
* If not resolved after X minutes → send to secondary contact  
* If persistent → send to team’s distribution list

No manual acknowledgment inside Prometheus; escalation and acknowledgment are managed externally.

Architecture idea: 

![prometheus architecture](./img/prometheus-arch.png)

# **Idea 3 (Sensu Go)**

A blackbox alerting system for monitoring HTTP services, hosted in the cloud, built on [**Sensu Go**](https://docs.sensu.io/sensu-go/latest/). The advantage that Prometheus doesn't have is the gestion with two administrators (*escalation*) and the API that is already there. 

# Technologies

* **Sensu Go** (backend, agent, checks, handlers)  
* **Sensu Go CLI & API** (configuration and orchestration)  
* **Google Cloud** (infrastructure)  
* **Kubernetes** (deployment, scaling)  
* **Docker** (containerized components)

Optional: **Grafana** for dashboards, Prometheus exporters if extended metrics are required.

Documentation that could help the project :

[https://docs.sensu.io/sensu-go/latest/observability-pipeline/observe-process/send-email-alerts/](https://docs.sensu.io/sensu-go/latest/observability-pipeline/observe-process/send-email-alerts/) 

Architecture Idea:

![sensu go architecture](./img/sensu-arch.png)

# Alerting Logic (Sensu Go)

* **Sensu Checks:** perform HTTP/HTTPS probes and collect metrics.  
* **Sensu Events:** generated whenever a check fails or threshold is exceeded.  
* **Sensu Handlers:** send email notifications, route to secondary contacts, or integrate with ticketing systems.  
* **Cooldowns:** managed using **occurrences** and **refresh** parameters in Sensu checks to prevent alert spam.  
* **Escalation:** configurable via multiple handlers, labels, and filters to target different admins based on severity or acknowledgement status.  
* **Logs and metrics:** all events and handler actions are stored in the Sensu backend; accessible via the API for reporting.

## Inspiration sources

[https://www.youtube.com/watch?v=r3oZVYVSbqg](https://www.youtube.com/watch?v=r3oZVYVSbqg)  
[https://www.youtube.com/watch?v=D0YKWvuJgwg](https://www.youtube.com/watch?v=D0YKWvuJgwg)  
