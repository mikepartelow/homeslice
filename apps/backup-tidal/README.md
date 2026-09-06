# Tidal Backup

Download a playlist from Tidal, store it in a local JSON file, push the JSON file to a Git repo.

## Setup

1. Create Tidal auth and refresh tokens.

```bash
% make login
```

If a scheduled backup reports that the refresh token has expired, run
`make login` again and update the deployment secret with the resulting
`tidal-creds.json` before the next scheduled run.

The Kubernetes deployment seeds a persistent credential file from that Secret.
Successful scheduled logins atomically save refreshed access and refresh tokens
to the persistent file, so subsequent CronJob pods use the latest OAuth session.
When the Secret is intentionally updated after another `make login`, its checksum
changes and the next job safely reseeds the persistent file.

2. Create config file `./backup-tidal.json`.

```json
{
    "playlist_id": "4d056fb5-99f9-46ec-8ff3-f2dddd41821f",
    "playlist_name": "taylor_swift_essentials"
}
```

- `playlist_id` is the id from Tidal's `Share > Copy Playlist Link`
- `playlist_name` is the base name of the file that `tidal-backup` will create

3. Backup playlist.

```bash
% export GITHUB_BACKUP_GIT_CLONE_URL=git@github.com:somebody/some-repo.git
% export GITHUB_BACKUP_AUTHOR_NAME='Your Name'
% export GITHUB_BACKUP_AUTHOR_EMAIL='your@email.address'
% make backup
```

A playlist JSON will be downloaded from Tidal, then committed and pushed to
`$GITHUB_BACKUP_GIT_CLONE_URL`.

`make backup` uses a `readonly` bind mount to mount your local `$HOME/.ssh` into the container, so you can authenticate to `$BACKUP_REPO`.


## Credits

All the hard work was done by [tamland](https://github.com/tamland/python-tidal)
