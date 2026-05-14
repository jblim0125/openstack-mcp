from enum import Enum
from typing import Any

from fastmcp import FastMCP

from openstack_mcp_server.tools.response.common import AsyncOperationResult
from openstack_mcp_server.tools.response.compute import (
    ComputeNodeUsage,
    Flavor,
    Server,
)

from .base import get_openstack_conn


class ServerActionEnum(str, Enum):
    """available actions without parameter for compute tools"""

    PAUSE = "pause"
    UNPAUSE = "unpause"
    SUSPEND = "suspend"
    RESUME = "resume"
    LOCK = "lock"
    UNLOCK = "unlock"
    RESCUE = "rescue"
    UNRESCUE = "unrescue"
    START = "start"
    STOP = "stop"
    SHELVE = "shelve"
    SHELVE_OFFLOAD = "shelve_offload"
    UNSHELVE = "unshelve"


class ComputeTools:
    """
    A class to encapsulate Compute-related tools and utilities.
    """

    def register_tools(self, mcp: FastMCP):
        """
        Register Compute-related tools with the FastMCP instance.
        """
        mcp.tool()(self.get_servers)
        mcp.tool()(self.get_server)
        mcp.tool()(self.create_server)
        mcp.tool()(self.get_flavors)
        mcp.tool()(self.get_compute_node_usage)
        mcp.tool()(self.action_server)
        mcp.tool()(self.update_server)
        mcp.tool()(self.delete_server)
        mcp.tool()(self.attach_volume)
        mcp.tool()(self.detach_volume)

    def get_servers(self) -> list[Server]:
        """
        Get the list of Compute servers.

        :return: A list of Server objects.
        """
        conn = get_openstack_conn()
        server_list = []
        for server in conn.compute.servers():
            server_list.append(Server(**server))

        return server_list

    def get_server(self, id: str) -> Server:
        """
        Get a specific Compute server.

        :param id: The ID of the server to retrieve.
        :return: A Server object.
        """
        conn = get_openstack_conn()
        server = conn.compute.get_server(id)
        return Server(**server)

    def create_server(
        self,
        name: str,
        image: str,
        flavor: str,
        networks: list[str],
        key_name: str | None = None,
        security_groups: list[str] | None = None,
        user_data: str | None = None,
    ) -> Server:
        """
        Create a new Compute server.

        IMPORTANT — asynchronous: Nova accepts the create immediately and
        the returned Server typically carries `status="BUILDING"`. The
        guest scheduling, image staging, network plumbing, and boot all
        happen on nova-compute over the next 30-120 seconds, after which
        the status converges to `ACTIVE`. The BUILDING status in this
        response is NORMAL — do NOT poll `get_server` to wait for
        ACTIVE; the create has been accepted.

        Image, flavor, and each entry in networks may be provided as either a
        UUID or a name; the OpenStack SDK resolves names to IDs server-side.
        Use `get_images`, `get_flavors`, and `get_networks` to discover values.

        :param name: The name of the server.
        :param image: The ID or name of the image to use.
        :param flavor: The ID or name of the flavor to use.
        :param networks: One or more network IDs or names to attach. Order
            preserved; the first entry becomes the primary interface.
        :param key_name: The name of the key pair to use.
        :param security_groups: A list of security group names to attach.
        :param user_data: User data (cloud-init script) to pass to the server.
        :return: A Server object
        """
        conn = get_openstack_conn()
        server_kwargs: dict[str, Any] = {
            "name": name,
            "image": image,
            "flavor": flavor,
            "network": networks,
            "key_name": key_name,
            "security_groups": security_groups,
            "userdata": user_data,
            "auto_ip": False,
            "wait": False,
        }
        server_kwargs = {
            k: v for k, v in server_kwargs.items() if v is not None
        }

        resp = conn.create_server(**server_kwargs)
        # The cloud-layer create_server returns a Munch with limited fields.
        # Refetch via compute v2 to populate the full Pydantic schema.
        server = conn.compute.get_server(resp.id)

        return Server(**server)

    def get_flavors(self) -> list[Flavor]:
        """
        Get flavors (server hardware configurations).

        :return: A list of Flavor objects.
        """
        conn = get_openstack_conn()
        flavor_list = []
        for flavor in conn.compute.flavors():
            flavor_list.append(Flavor(**flavor))
        return flavor_list

    def get_compute_node_usage(
        self, host: str | None = None
    ) -> list[ComputeNodeUsage]:
        """
        Aggregate per-compute-node resource usage, counting only servers
        currently in ACTIVE status. PAUSED, RESCUED, SUSPENDED, SHUTOFF,
        and SHELVED servers are explicitly NOT summed — only guests that
        are actively executing on the hypervisor count toward `*_running`.

        OpenStack hypervisor stats (and the Horizon dashboard) include
        resources reserved by SHUTOFF / SHELVED VMs, because Nova keeps the
        claim so the VM can be restarted on the same host. This tool
        re-aggregates flavor specs from ACTIVE servers only, so the result
        reflects what is actually executing on each host.

        The response carries Nova's reported numbers (`*_reported`)
        alongside the running-only aggregation (`*_running`), so the gap
        between "claimed" and "actually running" is visible at a glance.

        Requires the admin role (lists hypervisors and all-projects
        servers).

        :param host: Optional exact hypervisor hostname (matched against
            `hv.name` / `server.OS-EXT-SRV-ATTR:host`). When provided, only
            that node is returned and only its ACTIVE servers are summed.
            Omit to return every node.
        :return: A list of ComputeNodeUsage objects.
        """
        conn = get_openstack_conn()

        server_kwargs: dict[str, Any] = {
            "all_projects": True,
            "status": "ACTIVE",
            "details": True,
        }
        if host:
            server_kwargs["host"] = host

        actual: dict[str, dict[str, int]] = {}
        for server in conn.compute.servers(**server_kwargs):
            hostname = getattr(server, "hypervisor_hostname", None)
            if not hostname:
                continue
            flavor = server.flavor or {}
            bucket = actual.setdefault(
                hostname,
                {"vcpus": 0, "ram": 0, "disk": 0, "count": 0},
            )
            bucket["vcpus"] += int(flavor.get("vcpus", 0) or 0)
            bucket["ram"] += int(flavor.get("ram", 0) or 0)
            bucket["disk"] += int(flavor.get("disk", 0) or 0)
            bucket["count"] += 1

        zero = {"vcpus": 0, "ram": 0, "disk": 0, "count": 0}
        result: list[ComputeNodeUsage] = []
        for hv in conn.compute.hypervisors(details=True):
            if host and hv.name != host:
                continue
            a = actual.get(hv.name, zero)
            result.append(
                ComputeNodeUsage(
                    name=hv.name,
                    state=hv.state,
                    status=hv.status,
                    vcpus_total=hv.vcpus,
                    memory_mb_total=hv.memory_size,
                    disk_gb_total=hv.local_disk_size,
                    vcpus_used_reported=hv.vcpus_used,
                    memory_mb_used_reported=hv.memory_used,
                    disk_gb_used_reported=hv.local_disk_used,
                    running_vms_reported=hv.running_vms,
                    vcpus_used_running=a["vcpus"],
                    memory_mb_used_running=a["ram"],
                    disk_gb_used_running=a["disk"],
                    running_vm_count=a["count"],
                )
            )
        return result

    def action_server(self, id: str, action: str) -> AsyncOperationResult:
        """
        Issue a power-state / lifecycle action against a Compute server.

        IMPORTANT — these actions are ASYNCHRONOUS. Nova returns 202
        Accepted as soon as the request is queued (typically <1s), but
        the actual state transition is performed by nova-compute on the
        hypervisor and may take 5-30 seconds (longer for graceful guest
        OS shutdown on `stop`/`shutoff`).

        A successful return from this tool means the action was QUEUED,
        not that the target state has been reached. Do NOT call
        `get_server` in a tight loop to confirm — that produces noisy
        back-and-forth tool calls and the early reads will still show
        the old state. If state confirmation is genuinely required, wait
        at least 15 seconds and make a single follow-up `get_server`
        call.

        :param id: The ID of the server.
        :param action: The action to perform.
                      Available actions:
                      - pause: Pauses a server. Changes its status to PAUSED
                      - unpause: Unpauses a paused server and changes its status to ACTIVE
                      - suspend: Suspends a server and changes its status to SUSPENDED
                      - resume: Resumes a suspended server and changes its status to ACTIVE
                      - lock: Locks a server
                      - unlock: Unlocks a locked server
                      - rescue: Puts a server in rescue mode and changes its status to RESCUE
                      - unrescue: Unrescues a server. Changes status to ACTIVE
                      - start: Starts a stopped server and changes its status to ACTIVE
                      - stop: Stops a running server and changes its status to SHUTOFF
                      - shelve: Shelves a server
                      - shelve_offload: Shelf-offloads, or removes, a shelved server
                      - unshelve: Unshelves, or restores, a shelved server
                      Only above actions are currently supported
        :return: ServerActionResult acknowledging the queued action.
        :raises ValueError: If the action is not supported.
        :raises ConflictException: If the action cannot be performed in
            the server's current state (e.g. `stop` on an already-SHUTOFF
            server) — re-raised from openstacksdk.
        """
        conn = get_openstack_conn()

        action_methods = {
            ServerActionEnum.PAUSE.value: conn.compute.pause_server,
            ServerActionEnum.UNPAUSE.value: conn.compute.unpause_server,
            ServerActionEnum.SUSPEND.value: conn.compute.suspend_server,
            ServerActionEnum.RESUME.value: conn.compute.resume_server,
            ServerActionEnum.LOCK.value: conn.compute.lock_server,
            ServerActionEnum.UNLOCK.value: conn.compute.unlock_server,
            ServerActionEnum.RESCUE.value: conn.compute.rescue_server,
            ServerActionEnum.UNRESCUE.value: conn.compute.unrescue_server,
            ServerActionEnum.START.value: conn.compute.start_server,
            ServerActionEnum.STOP.value: conn.compute.stop_server,
            ServerActionEnum.SHELVE.value: conn.compute.shelve_server,
            ServerActionEnum.SHELVE_OFFLOAD.value: conn.compute.shelve_offload_server,
            ServerActionEnum.UNSHELVE.value: conn.compute.unshelve_server,
        }

        if action not in action_methods:
            raise ValueError(f"Unsupported action: {action}")

        action_methods[action](id)
        return AsyncOperationResult(resource_id=id, operation=action)

    def update_server(
        self,
        id: str,
        accessIPv4: str | None = None,
        accessIPv6: str | None = None,
        name: str | None = None,
        hostname: str | None = None,
        description: str | None = None,
    ) -> Server:
        """
        Update a Compute server's name, hostname, or description.

        :param id: The UUID of the server.
        :param accessIPv4: IPv4 address that should be used to access this server.
        :param accessIPv6: IPv6 address that should be used to access this server.
        :param name: The server name.
        :param hostname: The hostname to configure for the instance in the metadata service.
        :param description: A free form description of the server.
        :return: The updated Server object.
        """
        conn = get_openstack_conn()
        server_params = {
            "accessIPv4": accessIPv4,
            "accessIPv6": accessIPv6,
            "name": name,
            "hostname": hostname,
            "description": description,
        }
        server_params = {
            k: v for k, v in server_params.items() if v is not None
        }
        server = conn.compute.update_server(id, **server_params)
        return Server(**server)

    def delete_server(self, id: str) -> AsyncOperationResult:
        """
        Delete a Compute server.

        IMPORTANT — asynchronous: Nova returns 204 immediately after
        accepting the delete, but the actual teardown (guest shutdown +
        volume detach + resource release) is done by nova-compute and
        typically completes within 5-30 seconds. Do NOT poll
        `get_server` to confirm — once accepted the server WILL be
        deleted, and `get_server` will start returning NotFound a few
        seconds later.

        :param id: The UUID of the server.
        :return: AsyncOperationResult acknowledging the queued delete.
        """
        conn = get_openstack_conn()
        conn.compute.delete_server(id)
        return AsyncOperationResult(resource_id=id, operation="delete")

    def attach_volume(
        self, server_id: str, volume_id: str, device: str | None = None
    ) -> AsyncOperationResult:
        """
        Attach a volume to a Compute server.

        IMPORTANT — asynchronous: Nova accepts the attach immediately,
        but the volume transitions `available → attaching → in-use` over
        the next few seconds. Do NOT poll to confirm.

        :param server_id: The UUID of the server.
        :param volume_id: The UUID of the volume to attach.
        :param device: Name of the device such as, /dev/vdb. If you specify this parameter, the device must not exist in the guest operating system.
        :return: AsyncOperationResult acknowledging the queued attach.
        """
        conn = get_openstack_conn()
        conn.compute.create_volume_attachment(
            server_id, volume_id=volume_id, device=device
        )
        return AsyncOperationResult(
            resource_id=server_id,
            operation=f"attach_volume:{volume_id}",
        )

    def detach_volume(
        self, server_id: str, volume_id: str
    ) -> AsyncOperationResult:
        """
        Detach a volume from a Compute server.

        IMPORTANT — asynchronous: Nova accepts the detach immediately,
        but the volume transitions `in-use → detaching → available` over
        the next few seconds. Do NOT poll to confirm.

        :param server_id: The UUID of the server.
        :param volume_id: The UUID of the volume to detach.
        :return: AsyncOperationResult acknowledging the queued detach.
        """
        conn = get_openstack_conn()
        conn.compute.delete_volume_attachment(server_id, volume_id)
        return AsyncOperationResult(
            resource_id=server_id,
            operation=f"detach_volume:{volume_id}",
        )
