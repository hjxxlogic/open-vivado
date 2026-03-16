#!/usr/bin/env python3
"""Test report analyzer with real Vivado reports."""

import sys
import os

# Add scripts directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'skills/open-vivado/scripts'))

from vivado_client import VivadoClient


def test_report_analysis():
    """Test report analysis functionality."""
    client = VivadoClient()

    print("=" * 70)
    print("Testing Vivado Report Analyzer")
    print("=" * 70)

    try:
        # Close any existing project
        try:
            client.close_project()
        except:
            pass

        # Create and build project
        print("\n1. Creating project...")
        client.create_project("test_analyzer", "/home/hj/work/open-vivado/temp/test_analyzer",
                            "xc7a35tcpg236-1", force=True)

        print("2. Adding files...")
        client.add_source_file("/home/hj/work/open-vivado/temp/led_blink.v")
        client.add_constraint_file("/home/hj/work/open-vivado/temp/constraints.xdc")
        client.set_top_module("led_blink")

        print("3. Running synthesis...")
        client.launch_synthesis(jobs=4)
        client.wait_synthesis()
        client.open_synthesis_run()

        print("\n" + "=" * 70)
        print("SYNTHESIS ANALYSIS")
        print("=" * 70)
        print(client.analyze_utilization())

        print("\n" + "=" * 70)
        print("TIMING ANALYSIS")
        print("=" * 70)
        print(client.analyze_timing())

        print("\n" + "=" * 70)
        print("COMPLETE BUILD SUMMARY")
        print("=" * 70)
        print(client.get_build_summary())

        print("\n" + "=" * 70)
        print("Test completed successfully!")
        print("=" * 70)

    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    test_report_analysis()
