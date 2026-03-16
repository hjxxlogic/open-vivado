#!/usr/bin/env python3
"""Test script for Vivado client API."""

import sys
import os

# Add scripts directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'skills/open-vivado/scripts'))

from vivado_client import VivadoClient

def main():
    client = VivadoClient()

    print("=" * 60)
    print("Testing Vivado Client API")
    print("=" * 60)

    # Test connection
    print("\n1. Testing connection...")
    print(f"   Ping: {client.ping()}")
    print(f"   Version: {client.get_version()}")

    # Close any open project first
    try:
        client.close_project()
        print("\n   Closed existing project")
    except:
        pass

    # Create project
    print("\n2. Creating project...")
    result = client.create_project(
        name="test_api",
        path="/home/hj/work/open-vivado/temp/test_api",
        part="xc7a35tcpg236-1",
        force=True
    )
    print(f"   {result}")

    # Add files
    print("\n3. Adding files...")
    result = client.add_source_file("/home/hj/work/open-vivado/temp/led_blink.v")
    print(f"   Source: {result}")

    result = client.add_constraint_file("/home/hj/work/open-vivado/temp/constraints.xdc")
    print(f"   Constraints: {result}")

    # Set top module
    print("\n4. Setting top module...")
    result = client.set_top_module("led_blink")
    print(f"   {result}")

    # Get project info
    print("\n5. Project info:")
    info = client.get_project_info()
    for line in info.split('\n'):
        print(f"   {line}")

    # Launch synthesis
    print("\n6. Launching synthesis...")
    result = client.launch_synthesis(jobs=4)
    print(f"   {result}")

    # Wait for synthesis
    print("\n7. Waiting for synthesis...")
    result = client.wait_synthesis()
    print(f"   {result}")

    # Open synthesis run
    print("\n8. Opening synthesis run...")
    result = client.open_synthesis_run()
    print(f"   {result}")

    # Get reports
    print("\n9. Getting utilization report...")
    report = client.report_utilization()
    # Print first 30 lines
    lines = report.split('\n')[:30]
    for line in lines:
        print(f"   {line}")

    print("\n" + "=" * 60)
    print("Test completed successfully!")
    print("=" * 60)

if __name__ == "__main__":
    main()
