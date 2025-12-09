# Step-by-step local setup guide
Guide for setting up all parts of the solution locally for testing.

## List of contents
1. Python in docker.
2. Pub/Sub emulator.
3. Postgres + TimescaleDB.

## 1. Python in docker
We assume you have docker installed on your system.

1. Create a simple python project (e.g. a fastapi server) with
a `requirements.txt` file regarding dependencies.
>>server.py
```py
from fastapi import FastAPI

app = FastAPI()

@app.get("/")
def hello():
    return {"message": "Hello World"}
```

>>requirements.txt
```
fastapi
uvicorn
```

2. Create a `Dockerfile` file in you project's directory.
```Dockerfile
FROM python:3.11-slim

# You can set environment variables like that:
# ENV GOOGLE_CLOUD_PROJECT=alerting-platform-480719

WORKDIR /app

# Copy the `requirements.txt` file from the host filesystem to the container.
COPY requirements.txt .
# Install dependencies.
RUN pip install --no-cache-dir -r requirements.txt

# Copy the project files to the container.
COPY . .

# Run the server (note: command `CMD` can only be run once - only the last 
# one in this file is actually executed).
CMD ["uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8080"]
```
3. Build the docker image (run from the project directory; change `<PROJECT_NAME>` to the name of your project).
```sh
docker build -t <PROJECT_NAME> .
```
4. Run the container.
```sh
docker run -p <INNER_PORT>:<OUTER_PORT> <PROJECT_NAME>
```

> Note: if you want to clone an additional file upon `docker run`, run the command with option:
>```sh
>-v <FILE_PATH_HOST>:<FILE_PATH_CONTAINER>
>```

> Note(2): if you want to set an environment variable upon `docker run`, run the command with option:
>```sh
>-e <ENV_VAR_NAME>=<ENV_VAR_VALUE>
>```

The docker should now start and you should be able to see all stdout of your application in the terminal window where you ran the `docker run` command.

To monitor running containers, use `docker ps` (or `docker ps -a` if you want to see *all* containers which have run at least once).

## 2.0 Google Cloud CLI
Follow [this tutorial](https://docs.cloud.google.com/sdk/docs/install-sdk#deb).
> Note: if you have trouble executing some `gcloud` commands, it may be because you haven't enabled the appropriate API in the Google Cloud console (yes, you need to enable them manually to access certain commands).

Here are some links which may be helpful if you run into problems:
- [Enabling API in your project](https://docs.cloud.google.com/endpoints/docs/openapi/enable-api#console)
- [Application Default Credentials](https://docs.cloud.google.com/docs/authentication/application-default-credentials#personal)

## 2. Pub/Sub emulator
[Link to repo](https://github.com/googleapis/python-pubsub) (the examples from `README` are quite nice and simple).

Follow [this tutorial](https://docs.cloud.google.com/pubsub/docs/emulator) to install a Pub/Sub service emulator on your machine for local testing. However, there are a few caveats.

### Authentication
Even though you're not connecting to the cloud service, you're still required to provide Pub/Sub service credentials. It's convenient to do so using so called *[Application Default Credentials](https://docs.cloud.google.com/docs/authentication/application-default-credentials#personal)*, as they abstract the authentication process away from your code.

Note! The credentials for the Pub/Sub service **are not** the ones you use for gcloud. In fact, you need to generate new credentials for the service. Here's how:
```sh
gcloud auth application-default login
```
This command will create a file `$HOME/.config/gcloud/application_default_credentials.json` with automatically generated credentials.

Now, whenever you use a [Pub/Sub client library](https://docs.cloud.google.com/pubsub/docs/reference/libraries#client-libraries-usage-python), it will look for that file automatically (and if you move it to a different location, simply set the `GOOGLE_APPLICATION_CREDENTIALS` environment variable to the new file path).

### Docker
This is a note on the *Using the emulator* section.

Since you're using docker, you may encounter a problem with Pub/Sub service authentication, even if you followed the previous step. This is because the docker container doesn't have access to your entire filesystem (that's the point of containerization), and therefore cannot find the default app credentials file.

One way to overcome this issue is to specify to clone that auth file and set the appropriate env variable in the `docker run` command, as follows:
```sh
docker run -v <YOUR_HOME_DIR>/.config/gcloud/application_default_credentials.json:/application_default_credentials.json -e GOOGLE_APPLICATION_CREDENTIALS=/application_default_credentials.json -p 8080:8080 docker
```

### Emulator management from the console
Note that you **can** do some emulator management from the console. Some examples include:
```
gcloud beta pubsub topics list

gcloud beta pubsub subscriptions list

gcloud beta pubsub subscriptions delete MY_SUBSCRIPTION_NAME
```