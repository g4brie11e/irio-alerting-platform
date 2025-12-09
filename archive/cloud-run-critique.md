# Loose ideas for project technology - Cloud Run

**tldr**: Cloud Run seems straightforward for deployment in Google Cloud, **however** it makes running local tests **significantly more difficult**.

## Argument
It seems that right now the most promising tech stack for the project is thought to be the synthesis of:
- Cloud Run compute,
- some Google Cloud database (e.g. [TimescaleDB](./database-considerations.md)),
- Google Cloud Pub/Sub service.

It seems to be:
- easy to deploy,
- easy to code (there's rather seamless integration between different Google Cloud services in the form of APIs; you just need to generate credentials, put them in the right place, and import a library),
- easy to scale in production (just enable autoscaling in Cloud Run).

However, it seems **difficult to scale in testing** (local testing, that is). That's because we can't *emulate* cloud run locally.

Therefore, I suggest we take a step back and reconsider our compute option. In particular, I suggest we consider using **kubernetes** again:
- the integration with other Google Cloud services is, from what I gather, almost equally trivial,
- we will have some more configuration files to write, but we'd need to do something similar for testing Cloud Run locally anyways,
- running (and testing) it locally won't require significant additional effort.

### Answer : 
Yes, but GKE is significantly more complex to install, configure, and maintain.
For Cloud Run, we can test everything locally simply by using Docker (or Docker Compose), which already gives us an environment almost identical to what runs online.
We can’t emulate Cloud Run’s autoscaling behavior locally, but that isn’t required for the project — and even Caglar confirmed that scaling is not a priority at this stage.
So I think we should decide together, but from a complexity and productivity standpoint, Cloud Run + local Docker testing is still the simpler and more realistic option.
