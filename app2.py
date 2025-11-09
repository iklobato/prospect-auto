import argparse
import functools
import json
import logging
import os
import signal
import sys
import time
import traceback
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
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = "gpt-oss:latest"

OPENAI_API_KEY = os.getenv("_OPENAI_API_KEY")

SEARCH_AGENT_ID = os.getenv("SEARCH_AGENT_ID")
PROFILE_AGENT_ID = os.getenv("PROFILE_AGENT_ID")
ACTIVITY_AGENT_ID = os.getenv("ACTIVITY_AGENT_ID")
OUTREACH_AGENT_ID = os.getenv("OUTREACH_AGENT_ID")

BASE_URL = "https://api.phantombuster.com/api/v1"
BASE_URL_V2 = "https://api.phantombuster.com/api/v2"
HEADERS = {"X-Phantombuster-Key": PHANTOMBUSTER_API_KEY}
HEADERS_V2 = {"X-Phantombuster-Key": PHANTOMBUSTER_API_KEY, "Content-Type": "application/json"}


field_order = [
    "profileUrl",
    "firstName",
    "lastName",
    "fullName",
    "headline",
    "location",
    "industry",
    "profileImageUrl",
    "company",
    "companyId",
    "companyUrl",
    "company2",
    "companyUrl2",
    "companySlug",
    "jobTitle",
    "jobTitle2",
    "jobDateRange",
    "jobDateRange2",
    "school",
    "school2",
    "schoolDegree",
    "schoolDegree2",
    "schoolDateRange",
    "schoolDateRange2",
    "connectionDegree",
    "sharedConnections",
    "timestamp",
    "query",
    "posts",
    "articles",
    "activities",
    "positions",
    "experiences",
    "education",
    "summary",
    "skills",
    "languages",
    "personalizedMessage",
    "additionalInfo",
    "error",
    "vmid",
]


def fetch_all_containers(agent_id, before_ended_at=None, limit=None, mode=None, with_runtime_events=False):
    url = f"{BASE_URL_V2}/containers/fetch-all"
    params = {"agentId": agent_id}
    if before_ended_at:
        params["beforeEndedAt"] = before_ended_at
    if limit:
        params["limit"] = str(limit)
    if mode:
        params["mode"] = mode
    if with_runtime_events:
        params["withRuntimeEvents"] = "true"
    response = requests.get(url, headers=HEADERS_V2, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Fetch all containers response:\n{json.dumps(result, indent=2)}")
    return result


def get_container_results(container_id):
    url = f"{BASE_URL_V2}/containers/fetch-result-object/"
    params = {"id": container_id}
    response = requests.get(url, headers=HEADERS_V2, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Get container results response:\n{json.dumps(result, indent=2)}")
    return result


# def normalize_and_organize_profile(profile):
#
#     def convert_to_serializable(obj):
#         if obj is None:
#             return None
#         if isinstance(obj, datetime):
#             return obj.isoformat()
#         if isinstance(obj, (list, tuple)):
#             return [convert_to_serializable(item) for item in obj]
#         if isinstance(obj, dict):
#             return {k: convert_to_serializable(v) for k, v in obj.items()}
#         return obj
#
#     normalized = {}
#
#     profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
#     if profile_url:
#         normalized["profileUrl"] = str(convert_to_serializable(profile_url))
#
#     for key in field_order:
#         if key in profile:
#             value = convert_to_serializable(profile[key])
#             if value is not None and value != "" and str(value).lower() not in ["nan", "none", "null"]:
#                 normalized[key] = value
#
#     for key, value in profile.items():
#         if key not in normalized and key not in ["url", "linkedInUrl"]:
#             value = convert_to_serializable(value)
#             if value is not None and value != "" and str(value).lower() not in ["nan", "none", "null"]:
#                 normalized[key] = value
#
#     return normalized
#
# all_containers = fetch_all_containers(SEARCH_AGENT_ID, mode="all", limit=100)
# all_containers['containers'].sort(key=lambda x: x['createdAt'], reverse=True)
# last_finished_container = None
# for container in all_containers.get("containers"):
#     output_csv_path = Path(__file__).parent / f"output_search_agent_{container['id']}.csv"
#     if output_csv_path.exists():
#         logging.info(f"Output CSV for container {container['id']} already exists. Skipping download.")
#         last_finished_container = pd.read_csv(output_csv_path)
#         continue
#     if not container['status'] == 'finished':
#         logging.info(f'Container {container["id"]} status is {container["status"]}. Skipping.')
#         continue
#     container_result = get_container_results(container['id'])
#     container_result_object = container_result.get('resultObject')
#     if not container_result_object:
#         continue
#     container_result_object = json.loads(container_result_object)
#     download_url = container_result_object.get('csvURL')
#     content = requests.get(download_url).content.decode('utf-8')
#     df = pd.read_csv(StringIO(content))
#     logging.info(f"Downloaded {len(df)} profiles from container {container['id']}.")
#     output_csv_path = Path(__file__).parent / f"output_search_agent_{container['id']}.csv"
#     df.to_csv(output_csv_path, index=False)
#     logging.info(f"Saved profiles to {output_csv_path}.")
#     last_finished_container = df
#     break
#
# if last_finished_container.empty:
#     logging.error("No finished container found for the search agent.")
#     sys.exit(1)


def start_profiles_agent(profiles_df):
    url = f"{BASE_URL_V2}/agents/launch"
    data = {"id": PROFILE_AGENT_ID, "input": []}
    for _, row in profiles_df.iterrows():
        profile_url = row.get("profileUrl")
        if profile_url:
            data["input"].append({"profileUrl": profile_url})
    response = requests.post(url, headers=HEADERS_V2, json=data)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Enrich profiles response:\n{json.dumps(result, indent=2)}")
    return profiles_df.append()


# last_finished_container = last_finished_container[last_finished_container['profileUrl'].notna()]
# profiles_agent = start_profiles_agent(last_finished_container)
# output_enriched_csv_path = Path(__file__).parent / f"output_enriched_profiles.csv"
# profiles_agent.to_csv(output_enriched_csv_path, index=False)
# logging.info(f"Saved enriched profiles to {output_enriched_csv_path}.")
# logging.info("Process completed successfully.")

while True:
    all_containers = fetch_all_containers(PROFILE_AGENT_ID, mode="all", limit=1)
    containers = all_containers.get("containers", [])
    containers.sort(key=lambda x: x["createdAt"], reverse=True)
    if not containers:
        logging.error("No containers found for the profile agent.")
        sys.exit(1)
    last_container = containers[0]
    if last_container["status"] == "finished":
        logging.info(f"Profile agent container {last_container['id']} is finished.")
        break
    logging.info(f"Profile agent container {last_container['id']} status is {last_container['status']}. Waiting...")
    time.sleep(5)
#
# enriched_results = get_container_results(last_container['id'])
# enriched_result_object = enriched_results.get('resultObject')
# if not enriched_result_object:
#     logging.error("No result object found for the profile agent container.")
#     sys.exit(1)
# enriched_result_object = json.loads(enriched_result_object)
# download_url = enriched_result_object.get('csvURL')
# content = requests.get(download_url).content.decode('utf-8')
# enriched_df = pd.read_csv(StringIO(content))
output_enriched_csv_path = Path(__file__).parent / f"output_enriched_profiles_{last_container['id']}.csv"
# enriched_df.to_csv(output_enriched_csv_path, index=False)
# logging.info(f"Saved enriched profiles to {output_enriched_csv_path}.")
# logging.info("Process completed successfully.")

# start activity agent to fetch posts and activities and wait for it to finish
# def start_activity_agent(profiles_df):
#     url = f"{BASE_URL_V2}/agents/launch"
#     data = {"id": ACTIVITY_AGENT_ID, "input": []}
#     profiles_df = profiles_df[profiles_df['profileUrl'].notna()]
#     for _, row in profiles_df.iterrows():
#         profile_url = row.get("profileUrl")
#         if profile_url:
#             data["input"].append({"profileUrl": profile_url})
#     response = requests.post(url, headers=HEADERS_V2, json=data)
#     response.raise_for_status()
#     result = response.json()
#     logging.debug(f"Start activity agent response:\n{json.dumps(result, indent=2)}")
#     return result
#
# enriched_df = pd.read_csv(output_enriched_csv_path)
# activity_agent_launch = start_activity_agent(enriched_df)
# activity_agent_container_id = activity_agent_launch.get("containerId")
# if not activity_agent_container_id:
#     logging.error("Failed to start activity agent.")
#     sys.exit(1)
# logging.info(f"Started activity agent with container ID {activity_agent_container_id}.")

while True:
    activity_container = fetch_all_containers(ACTIVITY_AGENT_ID, limit=1)
    containers = activity_container.get("containers", [])
    containers.sort(key=lambda x: x["createdAt"], reverse=True)
    if not containers:
        logging.error("No containers found for the activity agent.")
        sys.exit(1)
    last_activity_container = containers[0]
    if last_activity_container["status"] == "finished":
        logging.info(f"Activity agent container {last_activity_container['id']} is finished.")
        break
    logging.info(f"Activity agent container {last_activity_container['id']} status is {last_activity_container['status']}. Waiting...")
    time.sleep(5)

# activity_results = get_container_results(last_activity_container['id'])
# activity_result_object = activity_results.get('resultObject')
#
# if not activity_result_object:
#     logging.error("No result object found for the activity agent container.")
#     sys.exit(1)
#
# activity_result_object = json.loads(activity_result_object)
# activity_data = pd.json_normalize(activity_result_object)
output_activity_csv_path = Path(__file__).parent / f"output_activities_{last_activity_container['id']}.csv"
# activity_data.to_csv(output_activity_csv_path, index=False)
# logging.info(f"Saved activities to {output_activity_csv_path}.")
# logging.info("Process completed successfully.")

# now merge enriched profiles with activities based on profileUrl
enriched_df = pd.read_csv(output_enriched_csv_path)
activities_df = pd.read_csv(output_activity_csv_path)
# merged_df = pd.merge(enriched_df, activities_df, on="profileUrl", how="left", suffixes=("", "_activity"))
# final_output_csv_path = Path(__file__).parent / f"final_output_profiles_{last_container['id']}.csv"
# merged_df.to_csv(final_output_csv_path, index=False)
# logging.info(f"Saved final merged profiles to {final_output_csv_path}.")


def get_prompt():
    prompt_file = Path(__file__).parent / "prompt.txt"
    if not prompt_file.exists():
        logging.error(f"Error: prompt.txt not found at {prompt_file}")
        return None
    with open(prompt_file, "r", encoding="utf-8") as f:
        return f.read()


def generate_message(p):
    prompt = get_prompt().format(profile=p)
    openai.api_key = OPENAI_API_KEY
    response = openai.responses.create(model="gpt-5", input=prompt)
    logging.debug(f"OpenAI generate response:\n{response.output_text}")
    return response.output_text


# response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
# if response.status_code != 200:
#     logging.error("Error: Ollama server is not running or not reachable.")
#     sys.exit(1)

# personalized_messages = []
# total = len(enriched_df)
# for i, (idx, row) in enumerate(enriched_df.iterrows(), start=1):
#     profile = row.to_dict()
#     profile_activities = activities_df[activities_df["profileUrl"] == profile.get("profileUrl")]
#     if not profile_activities.empty:
#         activities_list = profile_activities.to_dict(orient="records")
#         profile["activities"] = activities_list
#     logging.info(f"Processing {i}/{total} name: {profile.get('fullName')} profileUrl: {profile.get('profileUrl')}")
#     message = generate_message(profile)
#     enriched_df.at[idx, "personalizedMessage"] = message
#     personalized_messages.append(message)
#
# enriched_df["personalizedMessage"] = personalized_messages
final_output_with_messages_csv_path = Path(__file__).parent / f"final_output_profiles_with_messages_{last_container['id']}.csv"
# enriched_df.to_csv(final_output_with_messages_csv_path, index=False)
# logging.info(f"Saved final profiles with personalized messages to {final_output_with_messages_csv_path}.")
# logging.info("Process completed successfully.")


def start_outreach_agent(profiles_df):
    url = f"{BASE_URL_V2}/agents/launch"
    data = {"id": OUTREACH_AGENT_ID, "input": []}
    profiles_df = profiles_df[profiles_df["profileUrl"].notna() & profiles_df["personalizedMessage"].notna()]
    for _, r in profiles_df.iterrows():
        profile_url = r.get("profileUrl")
        _m = r.get("personalizedMessage")
        if profile_url and _m:
            data["input"].append({"profileUrl": profile_url, "personalizedMessage": _m})
    response = requests.post(url, headers=HEADERS_V2, json=data)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Start outreach agent response:\n{json.dumps(result, indent=2)}")
    return result

messages_df = pd.read_csv(final_output_with_messages_csv_path)
outreach_agent_launch = start_outreach_agent(messages_df)
outreach_agent_container_id = outreach_agent_launch.get("containerId")
if not outreach_agent_container_id:
    logging.error("Failed to start outreach agent.")
    sys.exit(1)
logging.info(f"Started outreach agent with container ID {outreach_agent_container_id}.")

while True:
    outreach_container = fetch_all_containers(OUTREACH_AGENT_ID, limit=1)
    containers = outreach_container.get("containers", [])
    containers.sort(key=lambda x: x["createdAt"], reverse=True)
    if not containers:
        logging.error("No containers found for the outreach agent.")
        sys.exit(1)
    last_outreach_container = containers[0]
    if last_outreach_container["status"] == "finished":
        logging.info(f"Outreach agent container {last_outreach_container['id']} is finished.")
        break
    logging.info(f"Outreach agent container {last_outreach_container['id']} status is {last_outreach_container['status']}. Waiting...")
    time.sleep(5)

logging.info("All processes completed successfully.")
