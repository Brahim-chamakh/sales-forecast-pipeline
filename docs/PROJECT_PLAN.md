# Project plan – explained simply

**Team:** Brahim (owns the Azure account; does the model, the API, the automatic deployment, the Azure setup) · Mohaned (does the pipeline functions, the dashboard, the monitoring)
**Repo:** https://github.com/Brahim-chamakh/sales-forecast-pipeline
**Mohaned's detailed instructions:** `docs/TEAMMATE_GUIDE.md`

---

## Part 0 – The words you need to know

| Word | What it means, simply |
|---|---|
| **Cloud / Azure** | Computers owned by Microsoft that we rent over the Internet. Azure is Microsoft's cloud. |
| **Azure for Students** | A free Azure account with $100 of credit for the year. It has limits (some regions and services are blocked). |
| **Resource** | Anything we create in Azure: a storage space, a database, an app… |
| **Resource group** | A folder that holds all our resources. Deleting the folder deletes everything inside it, which is how we clean up at the end. |
| **Region** | Where Microsoft's computers physically are (e.g. "France Central"). Our account only allows a few regions. |
| **Blob Storage** | Online folders to store files (like Google Drive for programs). Our folders: `input/`, `output/`, `rejected/`. |
| **Queue** | A waiting line of messages. One program puts a task in, another takes it out when it's ready. |
| **Poison queue** | A separate waiting line for tasks that failed 5 times, so they don't block everything. Also called a "dead-letter queue". |
| **Event Grid** | Azure's notification system: "a new file just arrived in `input/`" → it wakes up our code. |
| **Azure Function** | A small piece of code that runs only when something happens (a file arrives, a message waits, someone opens a URL). You pay nothing when it isn't running. |
| **API** | A small web service. Other programs send it data and get an answer back. Ours receives sales numbers and returns forecasts. |
| **Docker image / container** | A box containing our API + Python + libraries + the model. It runs the same way on any computer. |
| **Container Apps** | The Azure service that runs our Docker box. It can **scale to zero**: no traffic → no copy running → no cost. |
| **GHCR** | GitHub's storage for Docker images (free). |
| **Cosmos DB** | A database in Azure. We store one record per processed file. Free tier = free. |
| **Static website ($web)** | A simple web page hosted directly from Blob Storage. Our dashboard. |
| **Application Insights** | Azure's monitoring tool: it collects logs, response times and errors. |
| **KQL** | The query language to search those logs (a bit like SQL). |
| **Alert** | An automatic email when something goes wrong (e.g. too many errors). |
| **CI (Continuous Integration)** | On every `git push`, GitHub automatically checks the code (style + tests) and builds the Docker image. |
| **CD (Continuous Deployment)** | On every push to `main`, GitHub automatically updates Azure with the new code. |
| **GitHub Actions** | The GitHub feature that runs CI/CD. Our files: `ci.yml` and `deploy.yml`. |
| **Managed identity** | An "ID card" that Azure gives our app, so it can access storage/database **without a password**. |
| **OIDC** | The way GitHub proves to Azure "it's really me" **without storing a password**. |
| **Role (Contributor, Owner…)** | A permission level. Contributor = can create/change resources. Owner = can also give permissions to others. |
| **Azurite** | A fake Azure Storage that runs on your own PC, for free testing. |

---

## Part 1 – What the professor wants

### The project in one sentence
Someone drops a sales file into Azure → it is **checked automatically**, **put in a waiting line**, **sent to our ML model**, the **result is saved** and **shown on a web page**. Everything is monitored, updated automatically from GitHub, and costs almost nothing.

**Our version:** we upload the last 4 weeks of sales for a list of products → the model predicts **how many of each product will sell next week** → the products are shown on a web page, **from best seller to worst**.

### The journey of one file
```
1. We upload sales.csv into the input/ folder
2. Event Grid notices it → wakes up the "dispatcher" function
3. Dispatcher checks the file:
      bad file  → copied to rejected/ (with the reason)
      good file → a message is added to the waiting line (queue)
4. The "worker" function takes the message → sends the numbers to our API
5. The API (our model in a Docker box) predicts next week's sales
6. Worker saves the full result in output/ and a summary in Cosmos DB
7. The "recent" function gives the last 20 results to the web page
8. The dashboard shows them, refreshing every 30 seconds
If step 4 fails 5 times → the message goes to the poison queue
```

### Rules
- **Time:** 12 hours per student, over 15 days. Write your real hours in the time log.
- **Money:** $25 maximum, from Brahim's student credit. In practice it should be under $5.
- **Model:** small and fast (under 1 second). No big servers, no GPU.
- **Security:** **never** put a password or key in GitHub (−2 points).

### What we must hand in
| # | What | Who |
|---|---|---|
| D1 | The GitHub repo (public), with all the code | Both |
| D2 | A README explaining everything: diagram, region, dataset, results, how to deploy, the 3 log queries with screenshots, the Azure problems we hit and how we solved them | Both |
| D3 | A 1-page cost report: what we expected to spend, what we really spent on day 15, proof that we deleted everything | Brahim |
| D4 | The time log: one line per work session (date, name, task, duration, problem), total per person | Both |
| D5 | A 5-minute video: automatic deployment, a good file and a bad file going through, the dashboard updating, the monitoring | Both (Mohaned edits) |
| D6 | The oral defence: 10 min + 5 min questions. **Each of us explains his own part AND answers a question about the other's part** | Both |

### How we are graded (out of 20, + up to 3 bonus)
| Points | What is checked | Main owner |
|---|---|---|
| 4 | Model + API (results vs baseline, version number, 4 endpoints, tests, Docker image, scale to zero) | Brahim |
| 4 | The pipeline (Event Grid filter, checking/rejecting files, queue with retries and poison queue, no duplicates) | Mohaned |
| 2 | Database + dashboard (Cosmos DB, `/api/recent`, page refreshes by itself) | Mohaned |
| 3 | Monitoring (2 custom measures, 1 alert that really fired, 3 log queries) | Mohaned (+ Brahim for the API measures) |
| 3 | Automatic deployment + security (tests pass on GitHub, deployment without passwords, minimum permissions) | Brahim |
| 2 | Costs + student-account rules (region explained, budget alert, cost report, everything deleted) | Brahim |
| 2 | Documentation, video, defence | Both |

**Penalties:** a password in the repo **−2** · spending more than $25 **−2** · resources still running 48 h after the defence **−1**.

---

## Part 2 – The steps

**How to read it:** each step says **who**, **what it needs first** ("needs"), **what we do**, and **why**.
✅ done · 🔄 in progress · 🔁 can be done at the same time as the other person

### Who does what, in order

| Phase | Brahim | Mohaned |
|---|---|---|
| 0 – Model & repo | **1 → 6** ✅ | – |
| 1 – Work on our own PCs (at the same time 🔁) | **13 → 16** (13 ✅, 14 🔄) | **7 → 12** |
| 2 – Build everything in Azure | **17 → 27** (step 24 needs Mohaned's step 12) | waits, or improves the dashboard |
| 3 – Test in Azure + monitoring | – | **28 → 30** |
| 4 – Hand-in documents | **31, 37, 39** | **32, 33, 34** |
| Together | **35, 36, 38** | **35, 36, 38** |

**In short: Brahim 1–6 → Mohaned 7–12 (while Brahim does 13–23) → Brahim 24–27 → Mohaned 28–30 → both 31–38 → Brahim 39.**

---

### Phase 0 – The model and the code repository

1. **[Brahim] ✅ Choose the data and the goal.** Needs: –
   We use real sales from a UK online shop (UCI "Online Retail", 541,909 sales, free to use with credit). Goal: predict next week's sales of each product.

2. **[Brahim] ✅ Prepare the data and train the model.** Needs: 1
   - We clean the data (remove cancelled orders and returns) and count how many units of each product sold each week.
   - The model learns from "sales 1, 2, 3, 4 weeks ago" to guess "sales next week". We test it on the last 8 weeks, which it never saw.
   - **Result:** it's wrong by 36 units on average, against 42 for the simple rule "same as last week". So it's **14% better** than guessing.

3. **[Brahim] ✅ Save the model.** Needs: 2
   Saved as one small file, `model-1.0.0.joblib` (0.19 MB, 5 ms for 100 predictions). The version number lets us know which model is running.

4. **[Brahim] ✅ Create the GitHub repository and first drafts.** Needs: 3
   The repo holds all the code, with first drafts of the API, the functions, the dashboard, and the automatic-deployment files.

5. **[Brahim] ✅ Fix the first bugs.**
   - Image name in lowercase (GitHub refuses capital letters there).
   - Version number on the image.
   - Matching resource names.
   - Test settings.

6. **[Brahim] ✅ Prepare Mohaned's start.** Needs: 5
   This plan, his step-by-step guide, 4 test files, and his invitation to the repo.

### Phase 1 – Work on our own PCs (free, no Azure needed) 🔁

7. **[Mohaned] Install the tools and download the code.** Needs: 6
   Python 3.12, VS Code, Azure Functions tools, Azurite (fake Azure on your PC), Storage Explorer (to see files and queues). Download the repo and work on your own branch `feature/pipeline`, so you don't break `main`. *(Guide §1–2)*

8. **[Mohaned] Run the API on your PC.** Needs: 7
   The worker needs an API to talk to, so start Brahim's API locally (on `localhost:8000`). *(Guide §3)*

9. **[Mohaned] Fix and finish the 3 functions.** Needs: 7
   A first draft exists, but it has bugs. You need to add:
   - A way to use **Azurite** on your PC and real Azure in the cloud.
   - **Base64** encoding for queue messages (a real bug: without it, every message fails).
   - **One reused connection** to the API, with a **time limit**, so a frozen API doesn't block everything.
   - Saving the **10 best products** in the database, for the dashboard.
   - A log line used later by the monitoring queries. *(Guide §4)*

10. **[Mohaned] Test it on your PC + screenshots.** Needs: 8, 9
    - Good file → result in `output/`.
    - File with missing columns, and a `.txt` file → `rejected/`.
    - File with a word instead of a number → fails 5 times → **poison queue**.

    Write 3 lines explaining this failure case for the README. *(Guide §5)*

11. **[Mohaned] Finish the dashboard.** Needs: 9
    A first draft exists, but it only shows one product per file. Add:
    - A table of the latest file's products, **ranked from best to worst seller**.
    - A bar chart of the **top 10**.
    - Keep the history of the last 20 files, refreshing every 30 s.

    Test it with a fake data file. *(Guide §6)*

12. **[Mohaned] Send your work for review (Pull Request).** Needs: 10, 11
    On GitHub, ask to merge your branch into `main`. GitHub runs the tests automatically, and Brahim checks it in step 24.

13. **[Brahim] ✅ 🔁 Test the API on your PC.** Needs: 5
    A clean Python environment, **6 tests pass** (correct answer, wrong input refused, empty request refused…), and the code style check passes.

14. **[Brahim] 🔄 🔁 Put the API in a Docker box and test it.** Needs: 13
    - Build the box: Python + libraries + model + API.
    - Check it runs, answers `/health` and `/predict`, and stays **under 500 MB**.
    - Status: it runs and predicts ✅; size check in progress.

15. **[Brahim] 🔁 Get GitHub's checks green + publish the box.** Needs: 14
    - On every push, GitHub tests the code and builds the Docker box automatically.
    - We make the box **public** on GHCR, so Azure can download it without a password.

16. **[Brahim] 🔁 Add 2 measurements to the API.** Needs: 13
    The API counts the **number of predictions** and measures **how long each one takes**, then sends both to Application Insights. The professor asks for 2 custom measures.

### Phase 2 – Build everything in Azure (Brahim owns the account)

17. **[Brahim] Choose the region.** Needs: –
    Find a region that our student account **allows** AND where "Flex Consumption" functions exist. Write it in the time log, with any refusals.

18. **[Brahim] Create the base in Azure.** Needs: 17
    - The **resource group** (our folder, labelled `projet=dscc`).
    - **Cosmos DB first**, because it's the service most often refused, so we find out early.
    - **Storage**: the folders `input/`, `output/`, `rejected/`, the queue, and the website space.
    - **Monitoring**, with a daily limit of 0.2 GB of logs so it can't eat our credit.

19. **[Brahim] Set a budget alarm.** Needs: 18
    Budget $25, with an email at 20%, 50% and 80%.

20. **[Brahim] Put the API online (Container Apps).** Needs: 15, 18
    - Azure downloads our Docker box and runs it: small size (0.25 CPU, 0.5 GB of memory), **0 to 2 copies**, a health check on `/health`.
    - Proof 1: `curl https://<api>/predict` works from anywhere on the Internet.
    - Proof 2: a screenshot showing **0 copies running** after a few quiet minutes (= free when unused).

21. **[Brahim] Create the Function App (home of the 3 functions).** Needs: 18
    - Python 3.12, small size (512 MB).
    - Give it an **ID card (managed identity)** and **permissions** to read and write storage and the database, so no password is needed. Only the account owner can give permissions.
    - Give it its settings: where the storage, database and API are.

22. **[Brahim] Give Mohaned access to our Azure folder.** Needs: 18
    "Contributor" role on our resource group only. If it doesn't work, that's fine: Mohaned can deploy through GitHub.

23. **[Brahim] Let GitHub update Azure without a password (OIDC).** Needs: 18
    - Create an ID for GitHub in Azure, allowed to touch our resource group only.
    - Put 3 IDs in GitHub (these are not passwords).
    - Create a "production" environment on GitHub where **Brahim must click Approve** before each deployment.

24. **[Brahim] Merge Mohaned's work → first automatic deployment.** Needs: 12, 20, 21, 23
    After the merge into `main`, GitHub updates the API and sends the functions to Azure. Brahim clicks Approve.

25. **[Brahim] Prove the automatic deployment works.** Needs: 24
    - Change the version to 1.0.1, push, approve.
    - The API's `/version` now shows 1.0.1. This is the professor's proof of CI/CD.

26. **[Brahim] Connect Event Grid.** Needs: 24
    Tell Azure: "when a file arrives in `input/`, wake up the dispatcher". This only works once the dispatcher is online (step 24).

27. **[Mohaned + Brahim] Put the dashboard online.** Needs: 24
    - Mohaned writes the Function App's address in the web page.
    - Brahim uploads it to the website space and allows only that website to read the data (CORS).

### Phase 3 – Test in Azure + monitoring (Mohaned)

28. **[Mohaned] Full test in Azure.** Needs: 22, 26, 27
    - Upload the 4 test files into `input/`. This time nobody triggers anything by hand: Event Grid does it.
    - Check: good file → **on the dashboard in under 1 minute**; bad files → `rejected/`; wrong values → poison queue.
    - Screenshot everything.

29. **[Mohaned] Create the alert and make it ring.** Needs: 28
    - Rule: "more than 3 errors in 15 minutes → send an email".
    - Make it ring on purpose by uploading the bad file twice, then screenshot the email.

30. **[Mohaned] Write the 3 log queries + screenshots.** Needs: 28
    In Application Insights, write: predictions per hour, the 5 slowest files, and the count of successes and errors. Save them in `docs/kql-queries.md`.

### Phase 4 – Hand-in documents

31. **[Brahim] README, his sections.** Needs: 25
    Which region and why, the dataset and results, how to deploy step by step, an example API call, and **the table of Azure student-account problems and our solutions**.

32. **[Mohaned] README, his sections.** Needs: 30
    An example of an Event Grid notification and of a queue message, the failure case, and the 3 queries with screenshots.

33. **[Mohaned] Architecture diagram.** Needs: –
    A clear picture of the file's journey (draw.io), saved as `docs/architecture.png`. It can be done any time.

34. **[Both] Record the 5-minute video.** Needs: 25, 28, 29, 30
    Automatic deployment (Brahim) → upload a good file → dashboard updates → upload a bad file → monitoring + alert (Mohaned). Mohaned edits it.

35. **[Both] Time log.** Needs: after **every** session
    One line per session in `docs/time-log.md`: date, name, task, duration, problem. Totals per person.

36. **[Both] Rehearse the defence.** Needs: 34
    - 10 minutes, then practise questions.
    - Mohaned must be able to explain Docker, CI/CD and OIDC.
    - Brahim must be able to explain the queue, the poison queue and "no duplicates" (idempotence).

37. **[Brahim] Cost report.** Needs: 19, on **day 15**
    What we expected to spend, what Azure says we spent (filtered on our `projet=dscc` label), and why there's a difference.

38. **[Both] Oral defence.** Needs: 36

39. **[Brahim] Delete everything within 48 h after the defence.** Needs: 38
    - Delete the resource group (everything inside goes with it).
    - Take 2 screenshots proving it's gone.
    - Missing this costs **−1 point**.

### Bonus (+1 each, only if steps 1–36 all work)
- **[Brahim]** Describe the whole Azure setup in one file (Bicep), so it can be rebuilt with a single command.
- **[Mohaned]** Load test: send 100 files at once and look at how Azure adds copies to keep up.

---

## Part 3 – Who waits for whom

| Step | Waits for | Why |
|---|---|---|
| Mohaned 7 | Brahim 6 ✅ | Needs the repo |
| Brahim 20 | Brahim 15 | Azure downloads the Docker box from GitHub |
| Brahim 24 | **Mohaned 12** + Brahim 20, 21, 23 | Sends Mohaned's code to Azure resources that must already exist |
| Brahim 26 | Brahim 24 | Event Grid needs the dispatcher to be online |
| Mohaned 28 | **Brahim 22, 26, 27** | Needs access + the whole chain connected |
| Video 34 | 25 + 28–30 | It shows the deployment, the pipeline and the alert |

**Biggest risk:** Azure refusing a service in our region (database full, too many requests). That's why Brahim builds the Azure base (steps 17–18) **early**, while Mohaned works on his PC. Every refusal goes in the time log: it becomes the "problems and solutions" table in the README, which is graded.
