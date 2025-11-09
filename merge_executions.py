#!/usr/bin/env python3
"""
Merge All Phantombuster Execution Results

This script retrieves all execution runs (containers) for a Phantombuster agent
and merges all the result objects into a single JSON file. It uses the
Phantombuster API v2 endpoints to fetch all containers and their result objects.

Usage:
    uv run python merge_executions.py --agent-id <AGENT_ID> [--output <output.json>] [--mode <all|finalized>]
"""

import argparse
import json
import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

import requests
from dotenv import load_dotenv

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

PHANTOMBUSTER_API_KEY = os.getenv("PHANTOMBUSTER_API_KEY")
BASE_URL_V2 = "https://api.phantombuster.com/api/v2"
HEADERS_V2 = {"X-Phantombuster-Key": PHANTOMBUSTER_API_KEY, "Content-Type": "application/json"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def fetch_all_containers(agent_id: str, mode: str = "finalized", limit: Optional[int] = None) -> List[Dict]:
    """
    Fetch all containers (execution instances) for a specific agent.

    Args:
        agent_id: ID of the agent to fetch containers from
        mode: "all" returns all containers, "finalized" returns only completed ones
        limit: Maximum number of containers to return

    Returns:
        List of container objects with id, status, launchedAt, endedAt, etc.
    """
    url = f"{BASE_URL_V2}/containers/fetch-all"
    params = {"agentId": agent_id}
    if mode:
        params["mode"] = mode
    if limit:
        params["limit"] = str(limit)

    response = requests.get(url, headers=HEADERS_V2, params=params)
    response.raise_for_status()
    result = response.json()

    if result.get("status") == "success":
        containers = result.get("data", {}).get("containers", [])
        logging.info(f"Found {len(containers)} containers for agent {agent_id}")
        return containers

    logging.warning(f"No containers found or unexpected response format")
    return []


def fetch_container_result_object(container_id: str) -> Optional[Dict]:
    """
    Fetch the result object (output data) from a specific container.

    Args:
        container_id: ID of the container to fetch result object from

    Returns:
        Result object containing profiles, activities, or other data, or None if not found
    """
    url = f"{BASE_URL_V2}/containers/fetch-result-object"
    params = {"id": container_id}

    try:
        response = requests.get(url, headers=HEADERS_V2, params=params)
        response.raise_for_status()
        result = response.json()

        if result.get("status") == "success":
            container_data = result.get("data", {})
            result_object = container_data.get("resultObject")
            return result_object

        return None
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 404:
            logging.warning(f"Container {container_id} not found or has no result object")
            return None
        raise
    except Exception as e:
        logging.error(f"Error fetching container {container_id}: {e}")
        return None


def merge_profiles(all_profiles: List[Dict]) -> List[Dict]:
    """
    Merge profiles from multiple executions, deduplicating by profileUrl.
    When duplicates are found, keep the most recent data.

    Args:
        all_profiles: List of all profile dictionaries from all executions

    Returns:
        Deduplicated list of profiles
    """
    profile_map = {}

    for profile in all_profiles:
        profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
        if not profile_url:
            continue

        if profile_url not in profile_map:
            profile_map[profile_url] = profile
        else:
            existing = profile_map[profile_url]
            existing_timestamp = existing.get("timestamp", 0)
            new_timestamp = profile.get("timestamp", 0)

            if new_timestamp > existing_timestamp:
                profile_map[profile_url] = profile

    merged = list(profile_map.values())
    logging.info(f"Merged {len(all_profiles)} profiles into {len(merged)} unique profiles")
    return merged


def merge_all_executions(agent_id: str, mode: str = "finalized", limit: Optional[int] = None) -> Dict:
    """
    Retrieve all execution runs for an agent and merge their result objects.

    Args:
        agent_id: ID of the agent to fetch executions from
        mode: "all" or "finalized" - which containers to include
        limit: Maximum number of containers to process

    Returns:
        Dictionary containing merged results with metadata
    """
    logging.info(f"Fetching all containers for agent {agent_id} (mode: {mode})...")
    containers = fetch_all_containers(agent_id, mode=mode, limit=limit)

    if not containers:
        logging.warning("No containers found")
        return {
            "agentId": agent_id,
            "totalContainers": 0,
            "processedContainers": 0,
            "profiles": [],
            "metadata": {"mode": mode, "limit": limit},
        }

    all_profiles = []
    processed_count = 0
    failed_count = 0

    for i, container in enumerate(containers, 1):
        container_id = container.get("id")
        status = container.get("status")
        launched_at = container.get("launchedAt")
        ended_at = container.get("endedAt")

        logging.info(f"[{i}/{len(containers)}] Processing container {container_id} (status: {status})...")

        result_object = fetch_container_result_object(container_id)

        if result_object:
            profiles = result_object.get("profiles", [])
            if not profiles and isinstance(result_object, list):
                profiles = result_object
            if not profiles and isinstance(result_object, dict):
                profiles = [result_object]

            if profiles:
                for profile in profiles:
                    profile["_metadata"] = {
                        "containerId": container_id,
                        "containerStatus": status,
                        "launchedAt": launched_at,
                        "endedAt": ended_at,
                    }
                all_profiles.extend(profiles)
                processed_count += 1
                logging.info(f"  Found {len(profiles)} profiles in container {container_id}")
            else:
                logging.warning(f"  No profiles found in container {container_id}")
        else:
            failed_count += 1
            logging.warning(f"  Could not fetch result object for container {container_id}")

    merged_profiles = merge_profiles(all_profiles)

    return {
        "agentId": agent_id,
        "totalContainers": len(containers),
        "processedContainers": processed_count,
        "failedContainers": failed_count,
        "totalProfiles": len(all_profiles),
        "uniqueProfiles": len(merged_profiles),
        "profiles": merged_profiles,
        "metadata": {"mode": mode, "limit": limit},
    }


def main():
    parser = argparse.ArgumentParser(description="Merge all Phantombuster execution results into a single JSON file")
    parser.add_argument("--agent-id", required=True, help="Phantombuster agent ID to fetch executions from")
    parser.add_argument("--output", default="merged_results.json", help="Output JSON file path (default: merged_results.json)")
    parser.add_argument(
        "--mode",
        choices=["all", "finalized"],
        default="finalized",
        help="Container mode: 'all' returns all containers, 'finalized' returns only completed ones (default: finalized)",
    )
    parser.add_argument("--limit", type=int, help="Maximum number of containers to process")

    args = parser.parse_args()

    if not PHANTOMBUSTER_API_KEY:
        logging.error("Error: PHANTOMBUSTER_API_KEY not found in environment variables")
        return

    logging.info(f"Starting merge process for agent {args.agent_id}...")

    merged_data = merge_all_executions(agent_id=args.agent_id, mode=args.mode, limit=args.limit)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(merged_data, f, indent=2, ensure_ascii=False)

    logging.info(f"\nMerge completed successfully!")
    logging.info(f"  Total containers: {merged_data['totalContainers']}")
    logging.info(f"  Processed: {merged_data['processedContainers']}")
    logging.info(f"  Failed: {merged_data['failedContainers']}")
    logging.info(f"  Total profiles: {merged_data['totalProfiles']}")
    logging.info(f"  Unique profiles: {merged_data['uniqueProfiles']}")
    logging.info(f"  Output saved to: {output_path.absolute()}")


if __name__ == "__main__":
    main()
