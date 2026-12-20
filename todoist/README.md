# `backup-todoist`

Saves a Todoist account to a Git repository, as one JSON file: projects, sections, labels and active tasks, with every field that Todoist sends.

It doesn't save completed tasks, comments or attachments.

| Variable | |
| --- | --- |
| `TODOIST_TOKEN` | Your API token, from **Settings > Integrations > Developer** |
| `GITHUB_BACKUP_GIT_CLONE_URL` | Where to push, such as `git@github.com:you/todoist.git` |
| `GITHUB_BACKUP_AUTHOR_NAME`, `GITHUB_BACKUP_AUTHOR_EMAIL` | Who signs the commits |
| `GITHUB_BACKUP_PRIVATE_KEY_PATH` | An SSH key that can push; a deploy key is ideal |
| `SSH_KNOWN_HOSTS` | Path of a `known_hosts` file with the Git server's key |
| `TODOIST_BACKUP_FILENAME` | Default: `backup.json` |

The repository must already have at least one commit. Use a private one: it will hold your whole to-do list.

To try it without Git:

```console
$ TODOIST_TOKEN=... go run . -output backup.json
```

Temporary failures are retried. If any part of the account can't be read, the job fails and the last backup stays as it was.
