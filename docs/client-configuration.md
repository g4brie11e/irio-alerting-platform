# Client configuration

Or what monitoring/alerting features are available and how they can be configured.

## Monitoring features
- service discovery (TODO: consider how and when it may done)
- configurable sampling frequency and time window for metrics aggregation
- configurable set of *incidents*

### Incident - when is it triggered?
> Note: this section is only relevant if we choose to implement the incident logic and configuration ourselves. It may happen that we choose a ready-to-use incident configuration pipeline (e.g. using PromQL), in which case what follows is unimportant.

An incident consists of a set of conditions. It is triggered
when **all** of them are met.

A condition may refer to offending status code ranges or offending latency range and contains information about the minimum percentile of offending requests which trigger that condition.

> TODO: is there any simple way to add incidents shared between different endpoints (and would that make sense)? E.g. if the client had 5 server mirrors and would like to know their compounded availability and performance.

## Alerting features
- notification upon incident occurence
- alert escalation chain (up to 2 admins)
- notification cooldown and deduplication
- notification customization (severity, description)

## Configuration
What follows is an idea for the configuration file for one monitored endpoint of one client.
```yaml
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
