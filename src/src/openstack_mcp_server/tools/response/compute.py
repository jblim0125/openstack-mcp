from pydantic import BaseModel, ConfigDict, Field


class Server(BaseModel):
    class Flavor(BaseModel):
        id: str | None = Field(default=None, exclude=True)
        name: str | None = Field(
            default=None,
            validation_alias="original_name",
        )
        model_config = ConfigDict(validate_by_name=True)

    class Image(BaseModel):
        id: str | None = Field(default=None)

    class IPAddress(BaseModel):
        addr: str
        version: int
        type: str = Field(validation_alias="OS-EXT-IPS:type")

        model_config = ConfigDict(validate_by_name=True)

    class VolumeAttachment(BaseModel):
        id: str
        delete_on_termination: bool

    class SecurityGroup(BaseModel):
        name: str

    id: str
    name: str
    hostname: str | None = None
    description: str | None = None
    status: str | None = None
    flavor: Flavor | None = None
    image: Image | None = None
    addresses: dict[str, list[IPAddress]] | None = None
    key_name: str | None = None
    security_groups: list[SecurityGroup] | None = None
    accessIPv4: str | None = None
    accessIPv6: str | None = None
    attached_volumes: list[VolumeAttachment] | None = Field(default=None)


class Flavor(BaseModel):
    id: str
    name: str
    vcpus: int
    ram: int
    disk: int
    swap: int | None = None
    is_public: bool = Field(validation_alias="os-flavor-access:is_public")

    model_config = ConfigDict(validate_by_name=True)


class ComputeNodeUsage(BaseModel):
    """Per-hypervisor resource usage with running-only aggregation.

    `*_reported` mirrors what Nova / Horizon shows — it includes resources
    claimed by SHUTOFF/SHELVED VMs because Nova reserves them for restart.
    `*_running` is recomputed from ACTIVE servers only, so it reflects
    what is actually consuming CPU/RAM on the host right now.

    NOTE: From Nova microversion 2.88 (Wallaby, 2021) onward, the
    capacity and `*_reported` fields are removed from `/os-hypervisors`
    responses — Placement is the source of truth for those numbers.
    They are therefore Optional here, and may be None on modern clouds.
    The `*_running` fields are always populated because they are
    aggregated from `/servers`, not from hypervisor stats.
    """

    name: str
    state: str | None = None
    status: str | None = None

    vcpus_total: int | None = None
    memory_mb_total: int | None = None
    disk_gb_total: int | None = None

    vcpus_used_reported: int | None = None
    memory_mb_used_reported: int | None = None
    disk_gb_used_reported: int | None = None
    running_vms_reported: int | None = None

    vcpus_used_running: int
    memory_mb_used_running: int
    disk_gb_used_running: int
    running_vm_count: int
