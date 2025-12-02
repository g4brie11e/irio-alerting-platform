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
- Cloud compute: GKE | Cloud Run | App Engine | others
> ![compute options in Google Cloud](https://miro.medium.com/v2/resize:fit:4800/format:webp/1*jbV7khneMZ579GpQmiFwwg.png)

- Programming language & libraries: depends on the chosen compute option

## Testing

[System under test docs](./sut.md)