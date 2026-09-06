"""kubernetes Cronjob factory"""

import pulumi_kubernetes as kubernetes
import homeslice
from typing import Any, List, Optional


def cronjob(
    name: str,
    image: str,
    schedule: str,
    args: Optional[List[str]] = None,
    backoff_limit: int = 6,
    concurrency_policy: str = "Allow",
    restart_policy: str = "Never",
    env_from: Optional[List[kubernetes.core.v1.EnvFromSourceArgs]] = None,
    init_containers: Optional[List[kubernetes.core.v1.ContainerArgs]] = None,
    pod_security_context: Optional[kubernetes.core.v1.PodSecurityContextArgs] = None,
    volumes: Optional[List[kubernetes.core.v1.VolumeArgs]] = None,
    volume_mounts: Optional[List[kubernetes.core.v1.VolumeMountArgs]] = None,
    metadata: Optional[kubernetes.meta.v1.ObjectMetaArgs] = None,
    node_selector: Optional[Any] = None,
) -> kubernetes.batch.v1.CronJob:
    # pylint: disable=too-many-arguments,R0801
    """THE kubernetes Cronjob factory"""

    for a in ("args", "env_from", "volume_mounts", "volumes"):
        locals()[a] = locals()[a] or []

    metadata = metadata or homeslice.metadata(name)

    return kubernetes.batch.v1.CronJob(
        name,
        metadata=metadata,
        spec=kubernetes.batch.v1.CronJobSpecArgs(
            concurrency_policy=concurrency_policy,
            schedule=schedule,
            job_template=kubernetes.batch.v1.JobTemplateSpecArgs(
                spec=kubernetes.batch.v1.JobSpecArgs(
                    backoff_limit=backoff_limit,
                    ttl_seconds_after_finished=60 * 60 * 24,
                    template=kubernetes.core.v1.PodTemplateSpecArgs(
                        spec=kubernetes.core.v1.PodSpecArgs(
                            init_containers=init_containers or [],
                            node_selector=node_selector,
                            security_context=pod_security_context,
                            restart_policy=restart_policy,
                            containers=[
                                kubernetes.core.v1.ContainerArgs(
                                    name=name,
                                    image=image,
                                    args=args,
                                    env_from=env_from,
                                    volume_mounts=volume_mounts,
                                )
                            ],
                            volumes=volumes,
                        ),
                    ),
                ),
            ),
        ),
    )
