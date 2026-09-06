"""Resources for the homeslice/backup-tidal app."""

from pathlib import Path

import homeslice
import homeslice_config
import pulumi_kubernetes as kubernetes
from homeslice_secrets import (  # pylint: disable=no-name-in-module
    backup_tidal as BACKUP_TIDAL_SECRETS,
)

import pulumi

CONFIG_PATH = "/var/run/secrets/backup-tidal.json"
TIDAL_CREDS_SEED_PATH = "/var/run/secrets/tidal-creds.json"
TIDAL_CREDS_PATH = "/var/lib/backup-tidal/tidal-creds.json"
TIDAL_CREDS_DIRECTORY = str(Path(TIDAL_CREDS_PATH).parent)

SSH_FILES_PATH = "/ssh"
KNOWN_HOSTS_PATH = SSH_FILES_PATH + "/known_hosts"
PRIVATE_KEY_PATH = SSH_FILES_PATH + "/id_rsa"


GIT_SSH_COMMAND = f"ssh -i {PRIVATE_KEY_PATH} -o UserKnownHostsFile={KNOWN_HOSTS_PATH}"


class BackupTidal(pulumi.ComponentResource):
    """Backup Tidal app resources."""

    def __init__(self, name: str, config: homeslice_config.BackupTidalConfig, opts: pulumi.ResourceOptions | None = None):
        super().__init__("homeslice:backup_tidal:BackupTidal", name, {}, opts)

        image = config.image
        schedule = config.schedule

        config.git_clone_url = BACKUP_TIDAL_SECRETS.GIT_CLONE_URL
        config.ssh_private_key = BACKUP_TIDAL_SECRETS.SSH_PRIVATE_KEY.encode() if BACKUP_TIDAL_SECRETS.SSH_PRIVATE_KEY else None
        btg = homeslice.BackupToGithub(name, config)

        self.configmap = homeslice.configmap(
            name,
            btg.configmap_items
            | {
                "PATH_TO_CONFIG": CONFIG_PATH,
                "PATH_TO_CREDS": TIDAL_CREDS_PATH,
            },
        )

        self.ssh_secret = btg.ssh_secret  # this line does a lot more than it appears to do!

        self.secret = kubernetes.core.v1.Secret(
            name,
            metadata=homeslice.metadata(name),
            type="Opaque",
            string_data=btg.secret_items
            | {
                Path(CONFIG_PATH).name: BACKUP_TIDAL_SECRETS.CONFIG_JSON,
                Path(TIDAL_CREDS_SEED_PATH).name: BACKUP_TIDAL_SECRETS.TIDAL_CREDS_JSON,
            },
        )

        credentials_volume_name = f"{name}-credentials"
        self.credentials_pvc = kubernetes.core.v1.PersistentVolumeClaim(
            credentials_volume_name,
            metadata=homeslice.metadata(credentials_volume_name),
            spec=kubernetes.core.v1.PersistentVolumeClaimSpecArgs(
                access_modes=["ReadWriteOnce"],
                resources=kubernetes.core.v1.VolumeResourceRequirementsArgs(
                    requests={"storage": "16Mi"},
                    limits={"storage": "16Mi"},
                ),
            ),
        )

        volume_mounts = [
            kubernetes.core.v1.VolumeMountArgs(
                name=name,
                mount_path=str(Path(TIDAL_CREDS_SEED_PATH).parent),
                read_only=True,
            ),
            kubernetes.core.v1.VolumeMountArgs(
                name=credentials_volume_name,
                mount_path=TIDAL_CREDS_DIRECTORY,
            ),
        ]

        volumes = [
            kubernetes.core.v1.VolumeArgs(
                name=name,
                secret=kubernetes.core.v1.SecretVolumeSourceArgs(
                    secret_name=name,
                    default_mode=0o444,
                ),
            ),
            kubernetes.core.v1.VolumeArgs(
                name=credentials_volume_name,
                persistent_volume_claim=kubernetes.core.v1.PersistentVolumeClaimVolumeSourceArgs(
                    claim_name=credentials_volume_name,
                ),
            ),
        ]

        seed_credentials = kubernetes.core.v1.ContainerArgs(
            name="seed-credentials",
            image=image,
            command=["/venv/bin/python", "-c"],
            args=[
                "from lib.auth import seed_creds; "
                f'seed_creds("{TIDAL_CREDS_SEED_PATH}", "{TIDAL_CREDS_PATH}")'
            ],
            volume_mounts=volume_mounts,
        )

        self.cronjob = homeslice.cronjob(
            name,
            image,
            schedule,
            backoff_limit=1,
            concurrency_policy="Forbid",
            env_from=btg.env_from,
            init_containers=[seed_credentials],
            pod_security_context=kubernetes.core.v1.PodSecurityContextArgs(
                fs_group=65534,
                fs_group_change_policy="OnRootMismatch",
            ),
            volumes=btg.volumes + volumes,
            volume_mounts=btg.volume_mounts + volume_mounts,
        )

        self.register_outputs({})
