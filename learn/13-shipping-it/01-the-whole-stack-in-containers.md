[Sentinel-SME guide](../README.md) › Part 13: Shipping it

# 13.1 The whole stack in containers

In [the last chapter](../12-the-console/01-the-credit-analysts-console.md) we met the console Priya
uses. Behind it sit an API, a database, a scheduler and monitoring tools, each with its own needs.
"It works on my machine" is not a deployment. In this chapter we pack everything so it runs the same
on any machine, with one command.

## Containers, in one lunchbox

A **container** is a sealed package holding a program plus everything it needs to run: the right
Python, the right libraries, the right settings. Think of a tiffin carrier packed at home: whatever
office you take it to, lunch is exactly what you packed. **Docker** is the standard tool for building
and running containers. The recipe for one is an **image**; a running copy of that image is a
container. The older way, a full **virtual machine** per service, carries a whole operating system
each time and is much heavier.

## Two images from one recipe

Our `Dockerfile` builds two Python images, using a technique called a **multi-stage build**: one
stage installs libraries, and a slim final stage copies in only what is needed.

- **api**: the runtime, *serve* and *llm* library groups from Chapter 2.2. It can load the model and
  score companies, and nothing more: no tuning tool, no MLflow, no scheduler. Smaller means faster to
  start and fewer libraries that might need security patches.
- **worker**: adds the training and *ops* groups, for the scheduled jobs.

Both run as an ordinary user rather than the all-powerful "root" user, so a break-in would have
little to work with. The api image also checks its own `/health` page every 15 seconds.

## Docker Compose: the whole stack in one file

Running several containers by hand gets messy, so **docker compose** describes them all in one file,
`docker-compose.yml`, and starts them together:

```
browser ─► console (Next.js, :3000) ─► API (FastAPI, :8000) ─► Postgres (watchlists, runs)
                                         │
              mounted folders: data (serving store, document cache), artifacts (model), reports
```

By default it starts three services: Postgres, the API and the console. Optional **profiles** add
more when you want them: `scheduler` (the worker running Prefect's timetable), `mlflow` (the lab
notebook on port 5000) and `monitoring` (Prometheus on 9090 and Grafana on 3001).

A few decisions make it practical:

- **Data is mounted, not baked in.** The many gigabytes of data, the model bundle and the reports
  live in folders that the containers borrow from the laptop. Retraining never needs an image rebuild.
- **Memory limits on every service** keep the whole stack inside an 8 GB laptop.
- **Readiness.** The API reports not ready until the serving store and model have loaded, and the
  console waits for the API to be healthy before starting.

It's a dress rehearsal on the real stage, in costume, before opening night: the same images would run
on AWS in the next chapter, so testing them here tests what would ship.

> **A bump on the road:** remember the full disk in Chapter 3.1, and the data moving to another drive
> with a Windows "junction" (a signpost from the old folder to the new one)? Docker can't follow
> those signposts, so handing it the project's `data` folder wasn't enough. The fix was one setting,
> `SENTINEL_HOST_DATA`, that tells compose the data's real location. The lesson: containers see the
> world differently from your laptop, so test the exact setup that will run.

## Speed under load

With the stack running, a small load-testing script fires requests at the API. For a single stream of
requests, 95% of scores for already-seen companies came back within 110 milliseconds, comfortably
inside the 150 ms target. With eight requests at once, one API worker handled about 18 a second,
though waiting in the queue pushed the slowest responses past half a second. More API copies would
fix that, which is exactly what the cloud setup allows.

> **Try it:** first run the pipeline once (`uv run poe ingest`, `uv run poe dataset`,
> `uv run poe train`, then build the serving store as the walkthrough shows). Then `uv run poe up`
> builds and starts the stack: the console is at `http://localhost:3000` and the API at
> `http://localhost:8000`. `uv run poe down` stops it all.

*Want the details? See `walkthrough/13-docker/README.md`, `Dockerfile` and `docker-compose.yml`.*

So far: the whole system starts with one command and runs the same on any machine. Next, we write the
cloud version down as code, and grow CI to check all of it.

**Next →** [13.2 The cloud with Terraform, and CI](02-the-cloud-with-terraform.md)
