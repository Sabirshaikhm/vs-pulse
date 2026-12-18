"""Discover the phone's IPv4 camera address on Windows USB tethering."""

import ipaddress
import json
import os
import re
import subprocess


WINDOWS = os.name == "nt"
USB_ADAPTER = re.compile(
    r"rndis|remote\s+ndis|\bncm\b|android|usb.*(?:tether|ethernet|network)", re.I
)
WINDOWS_QUERY = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$leases = @(Get-CimInstance Win32_NetworkAdapterConfiguration -Filter 'IPEnabled = True')
$rows = @(
    foreach ($nic in Get-NetIPConfiguration -All) {
        if ($nic.NetAdapter.Status -ne 'Up') { continue }
        $lease = $leases | Where-Object { $_.InterfaceIndex -eq $nic.InterfaceIndex } |
            Select-Object -First 1
        [PSCustomObject]@{
            alias = $nic.InterfaceAlias
            description = $nic.InterfaceDescription
            gateways = @($nic.IPv4DefaultGateway | ForEach-Object { $_.NextHop })
            dhcp = $lease.DHCPServer
        }
    }
)
ConvertTo-Json -InputObject $rows -Depth 3 -Compress
"""


class USBCameraUnavailable(RuntimeError):
    """The phone's USB camera source is temporarily unavailable."""


def tether_addresses(rows, alias=""):
    candidates = []

    for row in rows:
        name = str(row.get("alias") or "")
        description = str(row.get("description") or "")

        if alias:
            selected = name.casefold() == alias.casefold()
        else:
            selected = bool(USB_ADAPTER.search(f"{name} {description}"))

        if not selected:
            continue

        addresses = []
        for value in [*(row.get("gateways") or []), row.get("dhcp")]:
            try:
                address = ipaddress.IPv4Address(str(value))
            except ValueError:
                continue

            if address.is_unspecified or address.is_loopback or address.is_multicast:
                continue
            if str(address) not in addresses:
                addresses.append(str(address))

        if addresses:
            candidates.append(addresses)

    if not candidates:
        raise USBCameraUnavailable(
            "USB tether adapter has no usable IPv4 address. "
            "Connect the phone and turn on USB tethering."
        )
    if len(candidates) > 1:
        raise USBCameraUnavailable(
            "Multiple USB network adapters are active. "
            "Set VISIONPULSE_USB_INTERFACE to the phone adapter name."
        )
    return candidates[0]


def usb_camera_urls():
    if not WINDOWS:
        raise USBCameraUnavailable("Automatic USB tether camera discovery requires Windows.")

    try:
        port = int(os.getenv("VISIONPULSE_USB_CAMERA_PORT", "8080"))
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise USBCameraUnavailable(
            "Set VISIONPULSE_USB_CAMERA_PORT to the port shown in IP Webcam."
        ) from None

    try:
        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", WINDOWS_QUERY],
            capture_output=True,
            text=True,
            encoding="utf-8-sig",
            errors="replace",
            timeout=8,
            check=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        rows = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise USBCameraUnavailable(
            "Windows could not read the USB tether network settings."
        ) from None

    alias = os.getenv("VISIONPULSE_USB_INTERFACE", "").strip()
    return [f"http://{address}:{port}/video" for address in tether_addresses(rows, alias)]
