# Demo video narration

Capstone "Event-driven ML pipeline on Azure" — 5-minute demo, English voice-over (`en-US-GuyNeural`).
One file per scene in `demo/audio/`, generated with `edge-tts`. Scene video length is aligned to its audio.

## Scene 1 — Architecture (0:00–0:40, target ~40s)

> Hello, and welcome to our capstone project: an event-driven machine learning pipeline on Azure.
> Here is how it works. A shop uploads a CSV file with four weeks of sales history into Blob Storage.
> Event Grid wakes up a dispatcher function, which checks the file is valid and puts a small message
> on a queue. A worker function picks up that message, calls our machine learning API to get a forecast,
> and saves the result to Blob Storage and to Cosmos DB. Finally, a dashboard shows the latest forecasts,
> refreshing every thirty seconds. Everything in blue here runs serverless, so we only pay when a file
> is actually processed.

## Scene 2 — The model (0:40–1:10, target ~30s)

> Our model predicts how many units of each product will sell next week, using the last four weeks as
> features. We trained a gradient boosting regressor with a Poisson loss, since sales counts are never
> negative. On eight weeks of unseen data, it reaches a mean error of about thirty-six units, fourteen
> percent better than simply repeating last week's sales. The whole model is under two hundred kilobytes
> and predicts in a few milliseconds.

## Scene 3 — CI/CD (1:10–2:10, target ~60s)

> Now let's see continuous deployment in action. We bump the API version number, add a matching test,
> and push to GitHub. This triggers our CI pipeline: linting, six automated tests, and building a Docker
> image. Once CI passes, a deploy workflow starts, but it waits here for manual approval — this protects
> our production environment from an accidental or unreviewed change. Once approved, it logs in to Azure
> using OpenID Connect, with no secret stored in GitHub, and updates both the container app and the
> function app. Calling the version endpoint now confirms the new version is live.

## Scene 4 — Valid file upload (2:10–2:50, target ~40s)

> Let's upload a valid sales file directly to the input container, using the Azure CLI. Event Grid
> detects the new blob immediately and triggers the dispatcher function, which validates the columns
> and queues it for inference. Within a few seconds, the worker calls the model and writes the result.
> Watching the dashboard, our new file appears at the top of the ranking, with its top ten products
> shown on the chart. From upload to forecast, end to end, in just a few seconds.

## Scene 5 — Invalid files and the poison queue (2:50–3:30, target ~40s)

> Not every file is valid, so let's test that too. First, a plain text file with the wrong extension —
> the dispatcher rejects it immediately and writes the reason as metadata on the blob in the rejected
> container. Next, a file with the right columns but a bad value in one cell. This one passes the
> dispatcher's checks, but the worker fails to parse it, retries, and after five attempts Azure Functions
> automatically moves it to a poison queue, so it never blocks the rest of the pipeline.

## Scene 6 — Observability (3:30–4:20, target ~50s)

> Everything in this pipeline is monitored with Application Insights. Here are our three KQL queries:
> predictions processed per hour, the five slowest files, and successes versus errors by component — you
> can see the failed attempts from our poison-queue file a moment ago. We also configured a metric alert
> that emails us whenever failed requests spike, and it fired exactly as expected during our testing,
> giving us confidence the pipeline will tell us when something breaks.

## Scene 7 — Costs and clean-up (4:20–5:00, target ~40s)

> Finally, a word on cost. Running on Azure for Students, we set a twenty-five euro budget with alerts
> at twenty, fifty and eighty percent. Our container app scales down to zero replicas when idle, so
> there's no cost between uploads — you can see it here at zero. After our oral defence, we'll run a
> clean-up script to delete every Azure resource within forty-eight hours. Thank you for watching.
