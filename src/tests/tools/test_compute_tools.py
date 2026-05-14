from unittest.mock import Mock, call

import pytest

from openstack.exceptions import ConflictException, NotFoundException

from openstack_mcp_server.tools.compute_tools import ComputeTools
from openstack_mcp_server.tools.response.common import AsyncOperationResult
from openstack_mcp_server.tools.response.compute import (
    ComputeNodeUsage,
    Flavor,
    Server,
)


class TestComputeTools:
    """Test cases for ComputeTools class."""

    def test_get_servers_success(self, mock_get_openstack_conn):
        """Test getting servers successfully."""
        mock_conn = mock_get_openstack_conn

        # Create mock server objects
        mock_server1 = {
            "name": "web-server-01",
            "id": "434eb822-3fbd-44a1-a000-3b511ac9b516",
            "status": "ACTIVE",
            "flavor": {
                "original_name": "m1.tiny",
                "vcpus": 1,
                "ram": 512,
                "disk": 1,
            },
            "image": {"id": "de527f30-d078-41f4-8f18-a23bf2d39366"},
            "addresses": {
                "private": [
                    {
                        "addr": "192.168.1.10",
                        "version": 4,
                        "OS-EXT-IPS:type": "fixed",
                    },
                ],
            },
            "key_name": "my-key",
            "security_groups": [{"name": "default"}],
        }

        mock_server2 = {
            "name": "db-server-01",
            "id": "ffd071fe-1334-45f6-8894-5b0bcac262a6",
            "status": "SHUTOFF",
            "flavor": {
                "original_name": "m1.small",
                "vcpus": 2,
                "ram": 2048,
                "disk": 20,
            },
            "image": {"id": "3d897e0e-4117-46bb-ae77-e734bb16a1ca"},
            "addresses": {
                "net1": [
                    {
                        "addr": "192.168.1.11",
                        "version": 4,
                        "OS-EXT-IPS:type": "fixed",
                    },
                ],
            },
            "key_name": None,
            "security_groups": [{"name": "default"}, {"name": "group1"}],
        }

        # Configure mock compute.servers()
        mock_conn.compute.servers.return_value = [mock_server1, mock_server2]

        # Test ComputeTools
        compute_tools = ComputeTools()
        result = compute_tools.get_servers()

        # Verify results
        expected_output = [
            Server(
                id="434eb822-3fbd-44a1-a000-3b511ac9b516",
                name="web-server-01",
                status="ACTIVE",
                flavor=Server.Flavor(id=None, name="m1.tiny"),
                image=Server.Image(id="de527f30-d078-41f4-8f18-a23bf2d39366"),
                addresses={
                    "private": [
                        Server.IPAddress(
                            addr="192.168.1.10",
                            version=4,
                            type="fixed",
                        ),
                    ],
                },
                key_name="my-key",
                security_groups=[Server.SecurityGroup(name="default")],
            ),
            Server(
                id="ffd071fe-1334-45f6-8894-5b0bcac262a6",
                name="db-server-01",
                status="SHUTOFF",
                flavor=Server.Flavor(id=None, name="m1.small"),
                image=Server.Image(id="3d897e0e-4117-46bb-ae77-e734bb16a1ca"),
                addresses={
                    "net1": [
                        Server.IPAddress(
                            addr="192.168.1.11",
                            version=4,
                            type="fixed",
                        ),
                    ],
                },
                key_name=None,
                security_groups=[
                    Server.SecurityGroup(name="default"),
                    Server.SecurityGroup(name="group1"),
                ],
            ),
        ]
        assert result == expected_output

        # Verify mock calls
        mock_conn.compute.servers.assert_called_once()

    def test_get_servers_empty_list(self, mock_get_openstack_conn):
        """Test getting servers when no servers exist."""
        mock_conn = mock_get_openstack_conn

        # Empty server list
        mock_conn.compute.servers.return_value = []

        compute_tools = ComputeTools()
        result = compute_tools.get_servers()

        # Verify empty list
        assert result == []

        mock_conn.compute.servers.assert_called_once()

    def test_get_server_success(self, mock_get_openstack_conn):
        """Test getting a specific server successfully."""
        mock_conn = mock_get_openstack_conn

        # Create mock server object
        mock_server = {
            "name": "test-server",
            "id": "fe4b6b9b-090c-4dee-ab27-5155476e8e7d",
            "status": "ACTIVE",
        }

        mock_conn.compute.get_server.return_value = mock_server

        compute_tools = ComputeTools()
        result = compute_tools.get_server(
            "fe4b6b9b-090c-4dee-ab27-5155476e8e7d",
        )

        expected_output = Server(
            name="test-server",
            id="fe4b6b9b-090c-4dee-ab27-5155476e8e7d",
            status="ACTIVE",
        )
        assert result == expected_output
        mock_conn.compute.get_server.assert_called_once_with(
            "fe4b6b9b-090c-4dee-ab27-5155476e8e7d",
        )

    def test_create_server_success(self, mock_get_openstack_conn):
        """Test creating a server successfully."""
        mock_conn = mock_get_openstack_conn

        # Mock the create and get operations
        mock_create_response = Mock()
        mock_create_response.id = "5f4ce035-79a3-4feb-a011-9c256789f380"

        mock_server = {
            "name": "new-server",
            "id": mock_create_response.id,
            "status": "BUILDING",
        }

        mock_conn.create_server.return_value = mock_create_response
        mock_conn.compute.get_server.return_value = mock_server

        compute_tools = ComputeTools()
        result = compute_tools.create_server(
            name="new-server",
            image="a6c3a174-b3d1-4019-8023-fef9518fbaff",
            flavor="c2.m4.d50",
            networks=["49173e57-f96e-474b-b36b-2f3f432ef7aa"],
        )

        expected_output = Server(
            name="new-server",
            id="5f4ce035-79a3-4feb-a011-9c256789f380",
            status="BUILDING",
        )
        assert result == expected_output

        expected_params = {
            "name": "new-server",
            "image": "a6c3a174-b3d1-4019-8023-fef9518fbaff",
            "flavor": "c2.m4.d50",
            "network": ["49173e57-f96e-474b-b36b-2f3f432ef7aa"],
            "auto_ip": False,
            "wait": False,
        }
        mock_conn.create_server.assert_called_once_with(**expected_params)
        mock_conn.compute.get_server.assert_called_once_with(
            mock_create_response.id,
        )

    def test_create_server_with_optional_params(self, mock_get_openstack_conn):
        """Test creating a server with optional parameters."""
        mock_conn = mock_get_openstack_conn

        mock_create_response = Mock()
        mock_create_response.id = "b6bcd30f-f150-4751-998e-fd7349f50160"

        mock_server = {
            "name": "server-with-options",
            "id": mock_create_response.id,
            "status": "BUILDING",
        }

        mock_conn.create_server.return_value = mock_create_response
        mock_conn.compute.get_server.return_value = mock_server

        compute_tools = ComputeTools()
        compute_tools.create_server(
            name="server-with-options",
            image="Rocky9.7-cloud",
            flavor="c2.m4.d50",
            networks=["external", "internal"],
            key_name="my-key",
            security_groups=["default", "web"],
            user_data="#!/bin/bash\necho 'Hello World'",
        )

        expected_params = {
            "name": "server-with-options",
            "image": "Rocky9.7-cloud",
            "flavor": "c2.m4.d50",
            "network": ["external", "internal"],
            "key_name": "my-key",
            "security_groups": ["default", "web"],
            "userdata": "#!/bin/bash\necho 'Hello World'",
            "auto_ip": False,
            "wait": False,
        }
        mock_conn.create_server.assert_called_once_with(**expected_params)
        mock_conn.compute.get_server.assert_called_once_with(
            mock_create_response.id,
        )

    def test_register_tools(self):
        """Test that tools are properly registered with FastMCP."""
        # Create FastMCP mock
        mock_mcp = Mock()
        mock_tool_decorator = Mock()
        mock_mcp.tool.return_value = mock_tool_decorator

        compute_tools = ComputeTools()
        compute_tools.register_tools(mock_mcp)

        mock_tool_decorator.assert_has_calls(
            [
                call(compute_tools.get_servers),
                call(compute_tools.get_server),
                call(compute_tools.create_server),
                call(compute_tools.get_flavors),
                call(compute_tools.get_compute_node_usage),
                call(compute_tools.action_server),
                call(compute_tools.update_server),
                call(compute_tools.delete_server),
                call(compute_tools.attach_volume),
                call(compute_tools.detach_volume),
            ],
        )
        assert mock_tool_decorator.call_count == 10

    def test_compute_tools_instantiation(self):
        """Test ComputeTools can be instantiated."""
        compute_tools = ComputeTools()
        assert compute_tools is not None
        assert hasattr(compute_tools, "register_tools")
        assert hasattr(compute_tools, "get_servers")
        assert callable(compute_tools.register_tools)
        assert callable(compute_tools.get_servers)

    def test_get_servers_docstring(self):
        """Test that get_servers has proper docstring."""
        compute_tools = ComputeTools()
        docstring = compute_tools.get_servers.__doc__

        assert docstring is not None
        assert "Get the list of Compute servers" in docstring
        assert "return" in docstring.lower() or "Return" in docstring

    def test_get_flavors_success(self, mock_get_openstack_conn):
        """Test getting flavors successfully."""
        mock_conn = mock_get_openstack_conn

        # Create mock flavor objects
        mock_flavor1 = {
            "id": "1",
            "name": "m1.tiny",
            "vcpus": 1,
            "ram": 512,
            "disk": 1,
            "swap": 0,
            "os-flavor-access:is_public": True,
        }

        mock_flavor2 = {
            "id": "2",
            "name": "m1.small",
            "vcpus": 2,
            "ram": 2048,
            "disk": 20,
            "swap": 0,
            "os-flavor-access:is_public": True,
        }

        mock_conn.compute.flavors.return_value = [mock_flavor1, mock_flavor2]

        compute_tools = ComputeTools()
        result = compute_tools.get_flavors()

        expected_output = [
            Flavor(
                id="1",
                name="m1.tiny",
                vcpus=1,
                ram=512,
                disk=1,
                swap=0,
                is_public=True,
            ),
            Flavor(
                id="2",
                name="m1.small",
                vcpus=2,
                ram=2048,
                disk=20,
                swap=0,
                is_public=True,
            ),
        ]
        assert result == expected_output
        mock_conn.compute.flavors.assert_called_once()

    def test_get_flavors_empty_list(self, mock_get_openstack_conn):
        """Test getting flavors when no flavors exist."""
        mock_conn = mock_get_openstack_conn
        mock_conn.compute.flavors.return_value = []

        compute_tools = ComputeTools()
        result = compute_tools.get_flavors()

        assert result == []
        mock_conn.compute.flavors.assert_called_once()

    def test_get_compute_node_usage_aggregates_active_only(
        self, mock_get_openstack_conn
    ):
        """ACTIVE servers are summed per host; SHUTOFF servers are filtered
        by the API call itself, and the response exposes the gap between
        Nova-reported usage and running-only aggregation."""
        mock_conn = mock_get_openstack_conn

        # Two ACTIVE servers on compute1, one on compute2.
        # SHUTOFF servers never reach this code because we pass
        # status='ACTIVE' to the servers() call.
        active_servers = [
            Mock(
                hypervisor_hostname="compute1",
                flavor={"vcpus": 2, "ram": 2048, "disk": 20},
            ),
            Mock(
                hypervisor_hostname="compute1",
                flavor={"vcpus": 4, "ram": 4096, "disk": 40},
            ),
            Mock(
                hypervisor_hostname="compute2",
                flavor={"vcpus": 1, "ram": 512, "disk": 10},
            ),
            # Transient server with no scheduled host — must be skipped
            Mock(hypervisor_hostname=None, flavor={"vcpus": 8, "ram": 1, "disk": 1}),
        ]

        # Nova-reported numbers include claims from SHUTOFF VMs, so they
        # are intentionally higher than the running-only totals above.
        hv1 = Mock(
            name="hv1-mock",  # Mock's `name` kwarg is reserved
            state="up",
            status="enabled",
            vcpus=16,
            memory_size=32768,
            local_disk_size=500,
            vcpus_used=10,
            memory_used=10240,
            local_disk_used=200,
            running_vms=5,
        )
        hv1.name = "compute1"
        hv2 = Mock(
            state="up",
            status="enabled",
            vcpus=8,
            memory_size=16384,
            local_disk_size=250,
            vcpus_used=2,
            memory_used=1024,
            local_disk_used=20,
            running_vms=2,
        )
        hv2.name = "compute2"

        mock_conn.compute.servers.return_value = iter(active_servers)
        mock_conn.compute.hypervisors.return_value = iter([hv1, hv2])

        result = ComputeTools().get_compute_node_usage()

        assert result == [
            ComputeNodeUsage(
                name="compute1",
                state="up",
                status="enabled",
                vcpus_total=16,
                memory_mb_total=32768,
                disk_gb_total=500,
                vcpus_used_reported=10,
                memory_mb_used_reported=10240,
                disk_gb_used_reported=200,
                running_vms_reported=5,
                vcpus_used_running=6,
                memory_mb_used_running=6144,
                disk_gb_used_running=60,
                running_vm_count=2,
            ),
            ComputeNodeUsage(
                name="compute2",
                state="up",
                status="enabled",
                vcpus_total=8,
                memory_mb_total=16384,
                disk_gb_total=250,
                vcpus_used_reported=2,
                memory_mb_used_reported=1024,
                disk_gb_used_reported=20,
                running_vms_reported=2,
                vcpus_used_running=1,
                memory_mb_used_running=512,
                disk_gb_used_running=10,
                running_vm_count=1,
            ),
        ]

        mock_conn.compute.servers.assert_called_once_with(
            all_projects=True,
            status="ACTIVE",
            details=True,
        )
        mock_conn.compute.hypervisors.assert_called_once_with(details=True)

    def test_get_compute_node_usage_handles_nova_2_88_null_fields(
        self, mock_get_openstack_conn
    ):
        """Regression: Nova microversion 2.88+ removed capacity / reported
        usage fields from /os-hypervisors — they return as None. The model
        must accept that without crashing, and the running-only aggregation
        must still come through (since it does not depend on hypervisor
        stats)."""
        mock_conn = mock_get_openstack_conn

        # ACTIVE server is still findable — the *_running side keeps working.
        mock_conn.compute.servers.return_value = iter(
            [
                Mock(
                    hypervisor_hostname="compute1",
                    flavor={"vcpus": 4, "ram": 8192, "disk": 80},
                ),
            ]
        )

        # Hypervisor stat fields come back as None on Wallaby+ clouds.
        hv = Mock(
            state="up",
            status="enabled",
            vcpus=None,
            memory_size=None,
            local_disk_size=None,
            vcpus_used=None,
            memory_used=None,
            local_disk_used=None,
            running_vms=None,
        )
        hv.name = "compute1"
        mock_conn.compute.hypervisors.return_value = iter([hv])

        result = ComputeTools().get_compute_node_usage()

        assert len(result) == 1
        assert result[0].name == "compute1"
        # Legacy / deprecated fields tolerated as None.
        assert result[0].vcpus_total is None
        assert result[0].vcpus_used_reported is None
        assert result[0].running_vms_reported is None
        # Running-only aggregation — the actual user-facing value — still works.
        assert result[0].vcpus_used_running == 4
        assert result[0].memory_mb_used_running == 8192
        assert result[0].running_vm_count == 1

    def test_get_compute_node_usage_host_filter(
        self, mock_get_openstack_conn
    ):
        """host filter narrows both API queries and the result set."""
        mock_conn = mock_get_openstack_conn

        # Even if multiple hypervisors come back from the API, only the
        # one matching `host` is returned. (Defense in depth: even with
        # API-side filtering on the servers call, hypervisors() returns
        # all nodes and must be post-filtered here.)
        hv_match = Mock(
            state="up",
            status="enabled",
            vcpus=8,
            memory_size=16384,
            local_disk_size=200,
            vcpus_used=4,
            memory_used=4096,
            local_disk_used=40,
            running_vms=2,
        )
        hv_match.name = "compute1"
        hv_other = Mock(
            state="up",
            status="enabled",
            vcpus=16,
            memory_size=32768,
            local_disk_size=500,
            vcpus_used=0,
            memory_used=0,
            local_disk_used=0,
            running_vms=0,
        )
        hv_other.name = "compute2"

        mock_conn.compute.servers.return_value = iter(
            [
                Mock(
                    hypervisor_hostname="compute1",
                    flavor={"vcpus": 2, "ram": 1024, "disk": 10},
                ),
            ]
        )
        mock_conn.compute.hypervisors.return_value = iter([hv_match, hv_other])

        result = ComputeTools().get_compute_node_usage(host="compute1")

        assert len(result) == 1
        assert result[0].name == "compute1"
        assert result[0].vcpus_used_running == 2
        mock_conn.compute.servers.assert_called_once_with(
            all_projects=True,
            status="ACTIVE",
            details=True,
            host="compute1",
        )

    def test_get_compute_node_usage_host_without_active_servers(
        self, mock_get_openstack_conn
    ):
        """Hypervisors with zero ACTIVE servers still appear, with running
        counters at zero — that's the signal the user wants when chasing
        'why does Nova say busy but nothing is actually running'."""
        mock_conn = mock_get_openstack_conn
        mock_conn.compute.servers.return_value = iter([])

        hv = Mock(
            state="up",
            status="enabled",
            vcpus=4,
            memory_size=8192,
            local_disk_size=100,
            vcpus_used=2,
            memory_used=2048,
            local_disk_used=20,
            running_vms=0,
        )
        hv.name = "idle-host"
        mock_conn.compute.hypervisors.return_value = iter([hv])

        result = ComputeTools().get_compute_node_usage()

        assert len(result) == 1
        assert result[0].name == "idle-host"
        assert result[0].vcpus_used_running == 0
        assert result[0].memory_mb_used_running == 0
        assert result[0].disk_gb_used_running == 0
        assert result[0].running_vm_count == 0
        # Reported numbers are still surfaced so the gap is visible.
        assert result[0].vcpus_used_reported == 2

    @pytest.mark.parametrize(
        "action",
        [
            "pause",
            "unpause",
            "suspend",
            "resume",
            "lock",
            "unlock",
            "rescue",
            "unrescue",
            "start",
            "stop",
            "shelve",
            "shelve_offload",
            "unshelve",
        ],
    )
    def test_action_server_success(self, mock_get_openstack_conn, action):
        """Test action_server with all supported actions."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"

        # Mock the action method to avoid calling actual methods
        action_method = getattr(mock_conn.compute, f"{action}_server")
        action_method.return_value = None

        compute_tools = ComputeTools()
        result = compute_tools.action_server(server_id, action)

        # The tool must surface a structured "accepted" signal so LLM
        # clients (Cursor, Claude, etc.) do not start polling get_server
        # to verify async transitions.
        assert isinstance(result, AsyncOperationResult)
        assert result.resource_id == server_id
        assert result.operation == action
        assert result.accepted is True
        assert result.note  # non-empty guidance string

        # Verify the correct method was called with server ID
        action_method.assert_called_once_with(server_id)

    def test_action_server_unsupported_action(self, mock_get_openstack_conn):
        """Test action_server with unsupported action raises ValueError."""
        server_id = "test-server-id"
        unsupported_action = "invalid_action"

        compute_tools = ComputeTools()

        with pytest.raises(
            ValueError,
            match=f"Unsupported action: {unsupported_action}",
        ):
            compute_tools.action_server(server_id, unsupported_action)

    def test_action_server_not_found(self, mock_get_openstack_conn):
        """Test action_server when server does not exist."""
        mock_conn = mock_get_openstack_conn
        server_id = "non-existent-server-id"
        action = "pause"

        # Mock the action method to raise NotFoundException
        mock_conn.compute.pause_server.side_effect = NotFoundException()

        compute_tools = ComputeTools()

        with pytest.raises(NotFoundException):
            compute_tools.action_server(server_id, action)

        mock_conn.compute.pause_server.assert_called_once_with(server_id)

    def test_action_server_conflict_exception(self, mock_get_openstack_conn):
        """Test action_server when action cannot be performed due to Conflict Exception."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        action = "start"

        # Mock the action method to raise ConflictException
        mock_conn.compute.start_server.side_effect = ConflictException()

        compute_tools = ComputeTools()

        with pytest.raises(ConflictException):
            compute_tools.action_server(server_id, action)

        mock_conn.compute.start_server.assert_called_once_with(server_id)

    def test_update_server_success(self, mock_get_openstack_conn):
        """Test updating a server successfully with all parameters."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"

        mock_server = {
            "name": "updated-server",
            "id": server_id,
            "status": "ACTIVE",
            "hostname": "updated-hostname",
            "description": "Updated server description",
            "accessIPv4": "192.168.1.100",
            "accessIPv6": "2001:db8::1",
        }

        mock_conn.compute.update_server.return_value = mock_server

        compute_tools = ComputeTools()
        server_params = mock_server.copy()
        server_params.pop("status")
        result = compute_tools.update_server(**server_params)

        expected_output = Server(**mock_server)
        assert result == expected_output

        expected_params = {
            "accessIPv4": "192.168.1.100",
            "accessIPv6": "2001:db8::1",
            "name": "updated-server",
            "hostname": "updated-hostname",
            "description": "Updated server description",
        }
        mock_conn.compute.update_server.assert_called_once_with(
            server_id, **expected_params
        )

    @pytest.mark.parametrize(
        "params",
        [
            {"param_key": "name", "value": "new-name"},
            {"param_key": "hostname", "value": "new-hostname"},
            {"param_key": "description", "value": "New description"},
            {"param_key": "accessIPv4", "value": "192.168.1.100"},
            {"param_key": "accessIPv6", "value": "2001:db8::1"},
        ],
    )
    def test_update_server_optional_params(
        self, mock_get_openstack_conn, params
    ):
        """Test updating a server with optional parameters."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"

        mock_server = {
            "id": server_id,
            "name": "original-name",
            "description": "Original description",
            "hostname": "original-hostname",
            "accessIPv4": "1.1.1.1",
            "accessIPv6": "::",
            "status": "ACTIVE",
            **{params["param_key"]: params["value"]},
        }

        mock_conn.compute.update_server.return_value = mock_server

        compute_tools = ComputeTools()
        result = compute_tools.update_server(
            id=server_id,
            **{params["param_key"]: params["value"]},
        )
        assert result == Server(**mock_server)

        expected_params = {params["param_key"]: params["value"]}
        mock_conn.compute.update_server.assert_called_once_with(
            server_id, **expected_params
        )

    def test_update_server_not_found(self, mock_get_openstack_conn):
        """Test updating a server that does not exist."""
        mock_conn = mock_get_openstack_conn
        server_id = "non-existent-server-id"

        # Mock the update_server method to raise NotFoundException
        mock_conn.compute.update_server.side_effect = NotFoundException()

        compute_tools = ComputeTools()

        with pytest.raises(NotFoundException):
            compute_tools.update_server(id=server_id)

        mock_conn.compute.update_server.assert_called_once_with(server_id)

    def test_delete_server_success(self, mock_get_openstack_conn):
        """Test deleting a server successfully."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"

        mock_conn.compute.delete_server.return_value = None

        compute_tools = ComputeTools()
        result = compute_tools.delete_server(server_id)

        # Acknowledgment, not None — keeps LLMs from polling the (now
        # vanishing) server to verify the delete.
        assert isinstance(result, AsyncOperationResult)
        assert result.resource_id == server_id
        assert result.operation == "delete"
        assert result.accepted is True
        mock_conn.compute.delete_server.assert_called_once_with(server_id)

    def test_delete_server_not_found(self, mock_get_openstack_conn):
        """Test deleting a server that does not exist."""
        mock_conn = mock_get_openstack_conn
        server_id = "non-existent-server-id"

        # Mock the delete_server method to raise NotFoundException
        mock_conn.compute.delete_server.side_effect = NotFoundException()

        compute_tools = ComputeTools()

        with pytest.raises(NotFoundException):
            compute_tools.delete_server(server_id)

        mock_conn.compute.delete_server.assert_called_once_with(server_id)

    def test_attach_volume_success(self, mock_get_openstack_conn):
        """Test attaching a volume to a server successfully."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        volume_id = "test-volume-id"

        mock_conn.compute.create_volume_attachment.return_value = None

        compute_tools = ComputeTools()
        result = compute_tools.attach_volume(server_id, volume_id)

        assert isinstance(result, AsyncOperationResult)
        assert result.resource_id == server_id
        assert result.operation == f"attach_volume:{volume_id}"
        mock_conn.compute.create_volume_attachment.assert_called_once_with(
            server_id, volume_id=volume_id, device=None
        )

    def test_attach_volume_with_device(self, mock_get_openstack_conn):
        """Test attaching a volume to a server with a specific device."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        volume_id = "test-volume-id"
        device = "/dev/vdb"

        mock_conn.compute.create_volume_attachment.return_value = None

        compute_tools = ComputeTools()
        result = compute_tools.attach_volume(server_id, volume_id, device)

        assert isinstance(result, AsyncOperationResult)
        assert result.resource_id == server_id
        mock_conn.compute.create_volume_attachment.assert_called_once_with(
            server_id, volume_id=volume_id, device=device
        )

    def test_attach_volume_exception(self, mock_get_openstack_conn):
        """Test attaching a volume when exception occurs."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        volume_id = "test-volume-id"

        mock_conn.compute.create_volume_attachment.side_effect = (
            NotFoundException()
        )

        compute_tools = ComputeTools()

        with pytest.raises(NotFoundException):
            compute_tools.attach_volume(server_id, volume_id)

        mock_conn.compute.create_volume_attachment.assert_called_once_with(
            server_id, volume_id=volume_id, device=None
        )

    def test_detach_volume_success(self, mock_get_openstack_conn):
        """Test detaching a volume from a server successfully."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        volume_id = "test-volume-id"

        mock_conn.compute.delete_volume_attachment.return_value = None

        compute_tools = ComputeTools()
        result = compute_tools.detach_volume(server_id, volume_id)

        assert isinstance(result, AsyncOperationResult)
        assert result.resource_id == server_id
        assert result.operation == f"detach_volume:{volume_id}"
        mock_conn.compute.delete_volume_attachment.assert_called_once_with(
            server_id, volume_id
        )

    def test_detach_volume_exception(self, mock_get_openstack_conn):
        """Test detaching a volume when exception occurs."""
        mock_conn = mock_get_openstack_conn
        server_id = "test-server-id"
        volume_id = "test-volume-id"

        mock_conn.compute.delete_volume_attachment.side_effect = (
            NotFoundException()
        )

        compute_tools = ComputeTools()

        with pytest.raises(NotFoundException):
            compute_tools.detach_volume(server_id, volume_id)

        mock_conn.compute.delete_volume_attachment.assert_called_once_with(
            server_id, volume_id
        )
