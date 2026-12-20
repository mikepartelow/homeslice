# homeslice

Small jobs that look after data living in other people's clouds.

Each job does one thing, exits, and leaves the scheduling to something else. They run every day on a one-node Kubernetes cluster at home, but anything that can start a container on a timer will do.

| Job | What it does | Written in |
| --- | --- | --- |
| [`backup-tidal`](tidal/) | Saves a TIDAL playlist to a Git repository | Python |
| [`sync-tidal-discovery`](tidal/) | Copies TIDAL's daily discovery mix into a playlist of your own | Python |
| [`backup-todoist`](todoist/) | Saves Todoist projects, sections, labels and tasks to a Git repository | Go |

## Why Git?

A backup is worth more when you can see what changed. The jobs write plain, stable JSON, so `git log -p` answers "which song vanished from my playlist in March?" A day without changes makes no commit.

## House rules

- **Never replace a good backup with a bad one.** If a service sends an incomplete answer, the job fails and the last backup stays as it was.
- **Never log a secret.** Unexpected errors are reported by type, because their text can contain tokens.
- **Run with as little as possible.** The images run as an unprivileged user, need no Linux capabilities, and trust only the SSH host keys you give them.

## Running a job

The images are `ghcr.io/mikepartelow/homeslice/<job>`, for `linux/amd64`. Pin the digest; each build on `main` prints it in its summary. The settings are environment variables, listed in each job's README.

## Working on it

You need [uv](https://docs.astral.sh/uv/) and [Go](https://go.dev/dl/).

```console
$ cd tidal && uv run pytest && uv run ruff check .
$ cd todoist && go test ./...
```

Pull requests run the same checks and build every image. Merging to `main` publishes them.

## Where did everything else go?

This repo used to be a whole Kubernetes smart home: light switches, buttons, a clock, a coffee machine and the Pulumi code to deploy it all. Those have retired. They're still in the [history](https://github.com/mikepartelow/homeslice/tree/03251077eed84a78faa5f2a35eceefaac387a4de).

## License

[MIT](LICENSE)
