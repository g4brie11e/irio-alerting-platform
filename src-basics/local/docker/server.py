from fastapi import FastAPI
from fastapi import BackgroundTasks
import os
from google.cloud import pubsub_v1

topic_name = 'projects/{project_id}/topics/{topic}'.format(
    project_id=os.getenv('GOOGLE_CLOUD_PROJECT'),
    topic='MY_TOPIC_NAME',  # Set this to something appropriate.
)

subscription_name = 'projects/{project_id}/subscriptions/{sub}'.format(
    project_id=os.getenv('GOOGLE_CLOUD_PROJECT'),
    sub='MY_SUBSCRIPTION_NAME',  # Set this to something appropriate.
)

def subscribe():
    with pubsub_v1.SubscriberClient() as subscriber:
        future = subscriber.subscribe(subscription_name, callback)
        print('hello there general')
        try:
            # Note: this waits indefinitely, so don't call
            # this in the main thread!
            # However, it is crucial to await this future,
            # as otherwise it isn't executed at all.
            future.result()
        except KeyboardInterrupt:
            future.cancel()
            future.result()

def publish(msg_bytes):
    with pubsub_v1.PublisherClient() as publisher:
        future = publisher.publish(topic_name, msg_bytes)
        future.result()

app = FastAPI()

# Do only once
@app.get('/prepare')
def prepare():
    with pubsub_v1.PublisherClient() as publisher:
        publisher.create_topic(name=topic_name)
    
    with pubsub_v1.SubscriberClient() as subscriber:
        subscriber.create_subscription(
            name=subscription_name, topic=topic_name)

data = "Hello World"

def callback(message):
    msg = message.data.decode('utf-8')
    print(f'called sub callback with message: {msg}')
    global data
    data = msg
    message.ack()

@app.get("/pub")
def pub():
    print('called /pub')
    publish(b'Hello there, General Kenobi.')
    return {"status": 200}

@app.get("/sub")
def sub(background_tasks: BackgroundTasks):
    print('called /sub')
    # Spawning a background task
    # so that the subscriber can keep receiving
    # events indefinitely without blocking this thread.
    background_tasks.add_task(subscribe)
    return {"status": 200}

@app.get("/read")
def read():
    print('called /read')
    return {"value": data}

@app.get("/append")
def append():
    print('called /append')
    global data
    data = data + '+'
    return {"status": 200}