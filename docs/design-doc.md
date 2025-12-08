# Design doc

A **blackbox** alerting system for monitoring HTTP services, hosted in the cloud.

## Project goals
- Product type: **SaaS**
- Monitored services: **HTTP** servers
- Monitoring type: **blackbox**
- Monitored data: HTTP codes (**availability**) and **latency** distribution
- Alert type: **email**
- Structured logs: collected for all **contact attempts** and **admin responses**
- Scalability: solution scalable within **one cluster**

## Technologies (to consider)
[related docs](./compute-services.md)

- Cloud compute: GKE | Cloud Run | App Engine | others
> ![compute options in Google Cloud](https://miro.medium.com/v2/resize:fit:4800/format:webp/1*jbV7khneMZ579GpQmiFwwg.png)

- Programming language & libraries: depends on the chosen compute option
- Distributed database solution: depends on the chosen compute option
> To consider:
>
> - etcd for alerting logic (comes with kubernetes, offers consensus protocol, key-value store should be enough for our purposes)
> - OpenTSDB for monitoring data (open source, time-series distributed database; **note**: it *may not* work well with the chosen compute - in that case this choice should be reconsidered)

## Features and configuration

[Client configuration docs](./client-configuration.md)

## Testing

[System under test docs](./sut.md)