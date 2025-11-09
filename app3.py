import json
import logging
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from io import StringIO
from pathlib import Path

import openai
import pandas as pd
import requests
from dotenv import load_dotenv

log_dir = Path(__file__).parent / "logs"
log_dir.mkdir(exist_ok=True)

log_filename = log_dir / f'app_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.FileHandler(log_filename, encoding="utf-8"), logging.StreamHandler()],
)

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)

PHANTOMBUSTER_API_KEY = os.getenv("PHANTOMBUSTER_API_KEY")
OPENAI_API_KEY = os.getenv("_OPENAI_API_KEY")

SEARCH_AGENT_ID = os.getenv("SEARCH_AGENT_ID")
PROFILE_AGENT_ID = os.getenv("PROFILE_AGENT_ID")
ACTIVITY_AGENT_ID = os.getenv("ACTIVITY_AGENT_ID")
OUTREACH_AGENT_ID = os.getenv("OUTREACH_AGENT_ID")

BASE_URL_V2 = "https://api.phantombuster.com/api/v2"
HEADERS_V2 = {"X-Phantombuster-Key": PHANTOMBUSTER_API_KEY, "Content-Type": "application/json"}


def fetch_all_containers(agent_id, headers, limit=None, mode=None):
    url = f"{BASE_URL_V2}/containers/fetch-all"
    params = {"agentId": agent_id}
    if limit:
        params["limit"] = str(limit)
    if mode:
        params["mode"] = mode
    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Fetch all containers response:\n{json.dumps(result, indent=2)}")
    return result


def get_container_results(container_id, headers):
    url = f"{BASE_URL_V2}/containers/fetch-result-object/"
    params = {"id": container_id}
    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Get container results response:\n{json.dumps(result, indent=2)}")
    return result


def wait_for_container_finished(agent_id, agent_name, headers):
    while True:
        all_containers = fetch_all_containers(agent_id, headers, limit=1, mode="all")
        containers = all_containers.get("containers", [])
        containers.sort(key=lambda x: x["createdAt"], reverse=True)
        if not containers:
            logging.error(f"No containers found for the {agent_name} agent.")
            sys.exit(1)
        last_container = containers[0]
        if last_container["status"] == "finished":
            logging.info(f"{agent_name.capitalize()} agent container {last_container['id']} is finished.")
            return last_container
        logging.info(f"{agent_name.capitalize()} agent container {last_container['id']} status is {last_container['status']}. Waiting...")
        time.sleep(5)


def start_agent(agent_id, input_data, agent_name, headers):
    url = f"{BASE_URL_V2}/agents/launch"
    data = {"id": agent_id, "input": input_data}
    response = requests.post(url, headers=headers, json=data)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Start {agent_name} agent response:\n{json.dumps(result, indent=2)}")
    return result


def get_prompt():
    prompt_file = Path(__file__).parent / "prompt.txt"
    if not prompt_file.exists():
        logging.error(f"Error: prompt.txt not found at {prompt_file}")
        sys.exit(1)
    with open(prompt_file, "r", encoding="utf-8") as f:
        return f.read()


def generate_message(profile, openai_api_key):
    prompt = get_prompt().format(profile=profile)
    openai.api_key = openai_api_key
    response = openai.responses.create(model="gpt-5", input=prompt)
    logging.debug(f"OpenAI generate response:\n{response.output_text}")
    return response.output_text


def _process_single_profile(idx, row, activities_df, openai_api_key):
    profile = row.to_dict()
    profile_activities = activities_df[activities_df["profileUrl"] == profile.get("profileUrl")]
    if not profile_activities.empty:
        activities_list = profile_activities.to_dict(orient="records")
        profile["activities"] = activities_list
    logging.info(f"Processing name: {profile.get('fullName')} profileUrl: {profile.get('profileUrl')}")
    message = generate_message(profile, openai_api_key)
    return idx, message


def generate_personalized_messages(enriched_df, activities_df, openai_api_key):
    personalized_messages = [None] * len(enriched_df)
    with ThreadPoolExecutor(max_workers=16) as executor:
        futures = {
            executor.submit(_process_single_profile, i, row, activities_df, openai_api_key): i
            for i, (_, row) in enumerate(enriched_df.iterrows())
        }
        for future in as_completed(futures):
            idx, message = future.result()
            personalized_messages[idx] = message
    return personalized_messages


def get_search_results(agent_id, headers):
    all_containers = fetch_all_containers(agent_id, headers, mode="all", limit=100)
    containers = all_containers.get("containers", [])
    containers.sort(key=lambda x: x["createdAt"], reverse=True)

    for container in containers:
        output_csv_path = Path(__file__).parent / f"output_search_agent_{container['id']}.csv"
        if output_csv_path.exists():
            logging.info(f"Output CSV for container {container['id']} already exists. Skipping download.")
            df = pd.read_csv(output_csv_path)
            if not df.empty:
                return df
            continue
        if container["status"] != "finished":
            logging.info(f'Container {container["id"]} status is {container["status"]}. Skipping.')
            continue
        container_result = get_container_results(container["id"], headers)
        container_result_object = container_result.get("resultObject")
        if not container_result_object:
            continue
        container_result_object = json.loads(container_result_object)
        download_url = container_result_object.get("csvURL")
        if not download_url:
            continue
        content = requests.get(download_url).content.decode("utf-8")
        df = pd.read_csv(StringIO(content))
        logging.info(f"Downloaded {len(df)} profiles from container {container['id']}.")
        df.to_csv(output_csv_path, index=False)
        logging.info(f"Saved profiles to {output_csv_path}.")
        return df

    logging.error("No finished container found for the search agent.")
    sys.exit(1)


def start_profile_agent(profiles_df, agent_id, headers):
    url = f"{BASE_URL_V2}/agents/launch"
    data = {"id": agent_id, "input": []}
    profiles_df_filtered = profiles_df[profiles_df["profileUrl"].notna()]
    for _, row in profiles_df_filtered.iterrows():
        profile_url = row.get("profileUrl")
        if profile_url:
            data["input"].append({"profileUrl": profile_url})
    if not data["input"]:
        logging.error("No valid profile URLs found to start profile agent.")
        sys.exit(1)
    response = requests.post(url, headers=headers, json=data)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Start profile agent response:\n{json.dumps(result, indent=2)}")
    return result


def main():
    search_df = get_search_results(SEARCH_AGENT_ID, HEADERS_V2)
    start_profile_agent(search_df, PROFILE_AGENT_ID, HEADERS_V2)

    profile_container = wait_for_container_finished(PROFILE_AGENT_ID, "profile", HEADERS_V2)
    output_enriched_csv_path = Path(__file__).parent / f"output_enriched_profiles_{profile_container['id']}.csv"

    enriched_df = pd.read_csv(output_enriched_csv_path)
    start_profile_agent(enriched_df, ACTIVITY_AGENT_ID, HEADERS_V2)

    activity_container = wait_for_container_finished(ACTIVITY_AGENT_ID, "activity", HEADERS_V2)
    output_activity_csv_path = Path(__file__).parent / f"output_activities_{activity_container['id']}.csv"

    activities_df = pd.read_csv(output_activity_csv_path)

    personalized_messages = generate_personalized_messages(enriched_df, activities_df, OPENAI_API_KEY)
    enriched_df["personalizedMessage"] = personalized_messages

    final_output_with_messages_csv_path = Path(__file__).parent / f"final_output_profiles_with_messages_{profile_container['id']}.csv"
    enriched_df.to_csv(final_output_with_messages_csv_path, index=False)
    logging.info(f"Saved final profiles with personalized messages to {final_output_with_messages_csv_path}.")

    outreach_input = []
    enriched_df_filtered = enriched_df[enriched_df["profileUrl"].notna() & enriched_df["personalizedMessage"].notna()]
    for _, row in enriched_df_filtered.iterrows():
        profile_url = row.get("profileUrl")
        message = row.get("personalizedMessage")
        if profile_url and message:
            outreach_input.append({"profileUrl": profile_url, "personalizedMessage": message})

    outreach_agent_launch = start_agent(OUTREACH_AGENT_ID, outreach_input, "outreach", HEADERS_V2)
    outreach_agent_container_id = outreach_agent_launch.get("containerId")
    if not outreach_agent_container_id:
        logging.error("Failed to start outreach agent.")
        sys.exit(1)
    logging.info(f"Started outreach agent with container ID {outreach_agent_container_id}.")

    wait_for_container_finished(OUTREACH_AGENT_ID, "outreach", HEADERS_V2)

    logging.info("All processes completed successfully.")


if __name__ == "__main__":
    main()
