# System under test

Testbed for the alerting platform.

## Features
- configurable **number** of running instances
- configurable **fault injection** to any instance
- each instance has a **health endpoint** (HTTP) which behaves according to the injected fault (or normally if none injected)
- **one** testbed manager instance which provides the **list of running instance addresses** (for service discovery) and **injects faults** to instances (defined by a test *scenario*)
- a series of **test scenarios** to be executed by the manager

## Fault injection
Every injected fault can be characterized by the following:
- status code distribution,
- latency distribution.

We'll only support independent distributions (status code is sampled independently of latency).

Both are configurable upon injection.

> E.g. we can have a fault where:
> - in 5% of cases the latency is 500ms,
> - in 10% of, possibly overlapping, cases the status code is 505,
> - default latency is 10ms and default status code is 200.

> Note: **if** we decide to implement some other mock endpoints, they'll need to follow the same fault pattern as the health endpoint.

## Test scenarios
A test scenario is supposed to simulate a number of faults happening in certain parts of the system (some number of instances).

It consists of a list of *phases* (which are to be transitioned to sequentially), where a phase is defined by:
- duration (how long this phase should last),
- fault distribution across all running instances (what kinds of faults should be injected to which instances at the start of the phase).

This configurability should enable testing of alerting logic (deduplication of messages, cooldowns, managing of overlapping incidents, etc.).

## Questions
- Do we **actually** need other endpoints than the health ones?
- Does the testbed need to **look as if** it performed some actual computations?
- If so, how about more complicated computations requiring **communication between instances**?