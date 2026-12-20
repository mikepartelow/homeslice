# TIDAL jobs

Two scheduled jobs and two tools, built on [tidalapi](https://github.com/EbbLabs/python-tidal).

| Command | What it does |
| --- | --- |
| `backup-tidal` | Saves one playlist to a Git repository, as JSON |
| `sync-tidal-discovery` | Copies the daily discovery mix into a playlist you own |
| `tidal-login` | Signs in through your browser and saves the credentials |
| `tidal-remedy` | Finds replacements for tracks that TIDAL has dropped |

## First, sign in

```console
$ uv run tidal-login tidal-creds.json
```

Open the link it prints. The file it writes gives access to your TIDAL account, so treat it like a password. The jobs only read it. If a job says that TIDAL rejected the credentials, run this again.

## `backup-tidal`

| Variable | |
| --- | --- |
| `PATH_TO_CONFIG` | A JSON file that names the playlist (below) |
| `PATH_TO_CREDS` | The file from `tidal-login` |
| `GITHUB_BACKUP_GIT_CLONE_URL` | Where to push, such as `git@github.com:you/playlists.git` |
| `GITHUB_BACKUP_AUTHOR_NAME`, `GITHUB_BACKUP_AUTHOR_EMAIL` | Who signs the commits |
| `GITHUB_BACKUP_PRIVATE_KEY_PATH` | An SSH key that can push; a deploy key is ideal |
| `GITHUB_BACKUP_SSH_KNOWN_HOSTS_PATH` | A `known_hosts` file with the Git server's key |
| `RATE_LIMIT_SLEEP_SECONDS` | Pause between pages of tracks. Default: 8 |

```json
{
    "playlist_id": "4d056fb5-99f9-46ec-8ff3-f2dddd41821f",
    "playlist_name": "taylor_swift_essentials"
}
```

The ID is the last part of the link from **Share > Copy playlist link**. The name becomes the file name.

The repository must already have at least one commit. To try it without Git, add `--output DIR`: the file goes there and nothing is pushed.

If the number of tracks doesn't match TIDAL's own count, the job fails and the backup stays as it was.

## `sync-tidal-discovery`

| Variable | |
| --- | --- |
| `PATH_TO_CREDS` | The file from `tidal-login` |
| `PLAYLIST_ID` | A playlist you own. **Its contents are replaced** |

Add `--dry-run` to look without changing anything.

New tracks are added before the old ones are removed. If TIDAL fails half way, the playlist still plays, and the next run tidies up.

## `tidal-remedy`

```console
$ PATH_TO_CREDS=tidal-creds.json uv run tidal-remedy backup.json "Found again"
```

Searches TIDAL for each track that a backup marks as unavailable, and puts the best matches in a new playlist. Have a listen before you trust it: it matches on name, artist and album.
