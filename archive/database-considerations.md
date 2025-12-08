# Loose ideas on project technology - database(s)

**tldr**: TimescaleDB is a postgres extension for time-series which is non-trivial to set up; client configurations can be stored in a simple blob storage.

## TimescaleDB
Due to [TimescaleDB's license not allowing it to run inside the Google Cloud SQL](https://forum.tigerdata.com/forum/t/timescale-and-google-cloud-service-sql/2455) we'd need to deploy it separately as a [Managed Service for TimescaleDB](https://www.tigerdata.com/docs/mst/latest/installation-mst). It seems **doable** (the tutorial even mentions Google Cloud specifically), but it **will require some work** to set up.

>Sidenote: here's a [nice explainer](https://www.tigerdata.com/blog/time-series-database-an-explainer#what-is-a-time-series-database) to basic TimescaleDB usage.

## Client configs and other miscellaneous data
In our solution we'll need a place to store different files (e.g. configuration files for our clients). This storage **doesn't** need to be low-latency or high-throughput.

Therefore, we can just use a simple [blob store](https://cloud.google.com/storage?hl=en) provided by Google Cloud.

>TODO: need to find a way to emulate it locally for testing.