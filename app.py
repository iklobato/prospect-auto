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
from pathlib import Path

import requests
from dotenv import load_dotenv


class InterruptHandler:
    """Centralized interrupt handling with decorator support"""

    _interrupted = False

    @classmethod
    def set_interrupted(cls):
        """Mark that an interrupt signal was received"""
        cls._interrupted = True
        logging.warning("\nInterrupt signal received. Finishing current operation and saving results...")

    @classmethod
    def is_interrupted(cls):
        """Check if an interrupt signal was received"""
        return cls._interrupted

    @classmethod
    def reset(cls):
        """Reset the interrupt flag"""
        cls._interrupted = False

    @classmethod
    def check_interrupt(cls, message=None):
        """Check for interrupt and raise KeyboardInterrupt if interrupted"""
        if cls._interrupted:
            if message:
                logging.warning(message)
            raise KeyboardInterrupt("Operation interrupted by user")

    @classmethod
    def handle_interrupt(cls, func):
        """Decorator to handle interrupts in functions"""

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            cls.reset()
            try:
                return func(*args, **kwargs)
            except KeyboardInterrupt:
                cls.set_interrupted()
                raise

        return wrapper


def signal_handler(signum, frame):
    """Handle interrupt signals (Ctrl+C) gracefully"""
    InterruptHandler.set_interrupted()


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
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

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


def get_output_directory(step_name):
    timestamp = datetime.now().strftime("%d%m%Y")
    base_dir = Path(__file__).parent / timestamp
    step_dir = base_dir / f"step{step_name}"
    step_dir.mkdir(parents=True, exist_ok=True)
    return step_dir


def get_output_filename(step_dir, base_name="output"):
    timestamp = datetime.now().strftime("%H%M%S")
    output_file = step_dir / f"{base_name}_{timestamp}.json"
    return output_file


def convert_to_serializable(obj):
    if obj is None:
        return None
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, (list, tuple)):
        return [convert_to_serializable(item) for item in obj]
    if isinstance(obj, dict):
        return {k: convert_to_serializable(v) for k, v in obj.items()}
    return obj


def normalize_and_organize_profile(profile):
    normalized = {}

    profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
    if profile_url:
        normalized["profileUrl"] = str(convert_to_serializable(profile_url))

    for key in field_order:
        if key in profile:
            value = convert_to_serializable(profile[key])
            if value is not None and value != "" and str(value).lower() not in ["nan", "none", "null"]:
                normalized[key] = value

    for key, value in profile.items():
        if key not in normalized and key not in ["url", "linkedInUrl"]:
            value = convert_to_serializable(value)
            if value is not None and value != "" and str(value).lower() not in ["nan", "none", "null"]:
                normalized[key] = value

    return normalized


def launch_agent(agent_id, argument=None, bonus_argument=None, save_argument=False, max_instance_count=None):
    url = f"{BASE_URL_V2}/agents/launch"
    payload = {"id": agent_id}
    if argument:
        payload["argument"] = argument
    if bonus_argument:
        payload["bonusArgument"] = bonus_argument
    if save_argument:
        payload["saveArgument"] = True
    if max_instance_count:
        payload["maxInstanceCount"] = max_instance_count

    response = requests.post(url, headers=HEADERS_V2, json=payload)
    if response.status_code != 200:
        logging.error(f"Error response: {response.status_code}")
        logging.error(f"Response text: {response.text}")
        try:
            error_data = response.json()
            logging.error(f"Error details:\n{json.dumps(error_data, indent=2)}")
        except ValueError:
            pass
    response.raise_for_status()
    result = response.json()
    logging.info(f"Launch agent response:\n{json.dumps(result, indent=2)}")
    return result


def fetch_agent_details(agent_id, with_manifest=False, with_agent_object=False, with_code=False, with_slaves=False, with_sub_slaves=False):
    url = f"{BASE_URL_V2}/agents/fetch"
    params = {"id": agent_id}
    if with_manifest:
        params["withManifest"] = "true"
    if with_agent_object:
        params["withAgentObject"] = "true"
    if with_code:
        params["withCode"] = "true"
    if with_slaves:
        params["withSlaves"] = "true"
    if with_sub_slaves:
        params["withSubSlaves"] = "true"
    response = requests.get(url, headers=HEADERS_V2, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Fetch agent details response:\n{json.dumps(result, indent=2)}")
    return result


def fetch_agent_output(agent_id, from_output_pos=None, prev_container_id=None, prev_status=None, prev_runtime_event_index=None):
    url = f"{BASE_URL_V2}/agents/fetch-output"
    params = {"id": agent_id}
    if from_output_pos is not None:
        params["fromOutputPos"] = from_output_pos
    if prev_container_id:
        params["prevContainerId"] = prev_container_id
    if prev_status:
        params["prevStatus"] = prev_status
    if prev_runtime_event_index is not None:
        params["prevRuntimeEventIndex"] = prev_runtime_event_index
    response = requests.get(url, headers=HEADERS_V2, params=params)
    if response.status_code == 404:
        logging.warning(f"Note: Agent output not available yet (404). Container may still be running.")
        return None
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Fetch agent output response:\n{json.dumps(result, indent=2)}")
    return result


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


def get_last_successful_container(agent_id):
    """
    Get the last successful container for an agent.
    If wait_for_running is True and there's a running container, wait for it to complete.

    Args:
        agent_id: Agent ID to fetch containers for
        wait_for_running: If True, wait for running containers to complete
        max_wait_time: Maximum time to wait for running container (seconds)
        poll_interval: Initial polling interval (seconds)

    Returns:
        Container ID of the last successful container, or None if not found
    """
    try:
        result = fetch_all_containers(agent_id, mode="all", limit=100)
    except Exception as e:
        logging.warning(f"Failed to fetch containers for agent {agent_id}: {e}")
        return None

    # sort all containers by createdAt descending
    result["containers"].sort(key=lambda x: x["createdAt"], reverse=True)

    for r in result["containers"]:
        if r["status"] == "finished" and r["exitCode"] == 0:
            logging.info(f"Found successful container {r['id']} for agent {agent_id}")
            return r["id"]

    return None


def stop_agent(agent_id):
    url = f"{BASE_URL_V2}/agents/stop"
    payload = {"id": agent_id}
    response = requests.post(url, headers=HEADERS_V2, json=payload)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Stop agent response:\n{json.dumps(result, indent=2)}")
    return result


def fetch_container_result_object(container_id):
    url = f"{BASE_URL_V2}/containers/fetch-output"
    params = {"id": container_id}
    response = requests.get(url, headers=HEADERS_V2, params=params)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Fetch container result object response:\n{json.dumps(result, indent=2)}")
    return result


def _log_container_instructions(container_id, agent_id=None):
    """Helper to log container ID instructions"""
    logging.warning("Stopping polling...")
    logging.info(f"Container ID: {container_id}")
    logging.info("You can check the PhantomBuster dashboard or fetch results later using:")
    if agent_id:
        logging.info(f"  uv run python app.py export --container-id {container_id}")
        logging.info(f"  make export AGENT_ID={agent_id} CONTAINER_ID={container_id}")
        return

    logging.info(f"  uv run python app.py export --container-id {container_id}")


@InterruptHandler.handle_interrupt
def search_prospects(search_url, max_wait_time=300, poll_interval=5):
    saved_container_id = None

    logging.info("Searching for prospects...")
    argument = {
        "sessionCookie": os.getenv("LINKEDIN_SESSION_COOKIE"),
        "search": search_url,
        "numberOfProfiles": int(os.getenv("NUMBER_OF_PROFILES", "100")),
    }
    result = launch_agent(SEARCH_AGENT_ID, argument)
    logging.info(f"Launch result:\n{json.dumps(result, indent=2)}")

    if not result:
        logging.error("Error: No response from API")
        return None

    status = result.get("status")
    if status and status != "success":
        logging.error(f"Error: API returned status: {status}")
        error_msg = result.get("message") or result.get("error", "No error message")
        logging.error(f"Error message: {error_msg}")
        return None

    data = result.get("data", {})
    if not data:
        logging.warning("No data field in response, checking if containerId is at top level...")
        container_id = result.get("containerId")
        if not container_id:
            logging.error(f"Error: No data returned from API. Full response:\n{json.dumps(result, indent=2)}")
            return None
        logging.info(f"Found containerId at top level: {container_id}")
        data = {"containerId": container_id}

    result_object = data.get("resultObject")

    if result_object:
        profiles = result_object.get("profiles")
        if profiles:
            logging.info("Agent completed successfully!")
            return result_object

    container_id = data.get("containerId")
    saved_container_id = container_id

    if container_id:
        logging.info(f"Container ID: {container_id}")
        logging.info(f"Polling for agent completion (max wait: {max_wait_time}s)...")
        logging.info("Press Ctrl+C to stop polling gracefully")

        start_time = time.time()
        interval = poll_interval

        while time.time() - start_time < max_wait_time:
            InterruptHandler.check_interrupt()

            try:
                time.sleep(interval)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, SEARCH_AGENT_ID)
                return container_id

            elapsed_time = int(time.time() - start_time)
            logging.info(f"Checking agent status... ({elapsed_time}s elapsed)")

            try:
                result = fetch_agent_output(SEARCH_AGENT_ID)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, SEARCH_AGENT_ID)
                return container_id

            if not result:
                interval = min(interval * 1.5, 60)
                continue

            status = None
            result_data = result.get("data", {})
            if result_data:
                status = result_data.get("status")
                current_container_id = result_data.get("containerId")

                if status == "success" and current_container_id == container_id:
                    logging.info("Agent completed successfully! Fetching result object...")
                    try:
                        container_result = fetch_container_result_object(container_id)
                        container_data = container_result.get("data", {})
                        result_object = container_data.get("resultObject", {})

                        profiles = result_object.get("profiles")
                        if profiles:
                            logging.info(f"Found {len(profiles)} profiles in result object")
                            return result_object
                    except Exception as e:
                        logging.warning(f"Could not fetch container result object: {e}")

            if status in ["error", "failure"]:
                logging.warning(f"Agent finished with status: {status}")
                error_msg = result_data.get("output", "Unknown error")
                logging.error(f"Error details: {error_msg}")
                break

            interval = min(interval * 1.5, 60)

    if InterruptHandler.is_interrupted():
        _log_container_instructions(saved_container_id or container_id, SEARCH_AGENT_ID)
        return saved_container_id or container_id

    logging.warning(f"Agent did not complete within {max_wait_time} seconds. Check PhantomBuster dashboard for results.")
    logging.info(f"Container ID: {container_id}")
    return None


def load_prospects_json(json_file):
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not data:
        return []
    if isinstance(data, list):
        return data
    return [data]


@InterruptHandler.handle_interrupt
def scrape_profiles_batch(profile_urls, max_wait_time=300, poll_interval=5):
    logging.info(f"Scraping {len(profile_urls)} profiles in batch...")

    argument = {"profileUrls": profile_urls}
    session_cookie = os.getenv("LINKEDIN_SESSION_COOKIE")
    if session_cookie:
        argument["sessionCookie"] = session_cookie

    result = launch_agent(PROFILE_AGENT_ID, argument)

    if not result:
        logging.error("Error: No response from API")
        return None

    status = result.get("status")
    if status and status != "success":
        logging.error(f"Error: API returned status: {status}")
        error_msg = result.get("message") or result.get("error", "No error message")
        logging.error(f"Error message: {error_msg}")
        return None

    data = result.get("data", {})
    if not data:
        logging.warning("No data field in response, checking if containerId is at top level...")
        container_id = result.get("containerId")
        if not container_id:
            logging.error(f"Error: No data returned from API. Full response:\n{json.dumps(result, indent=2)}")
            return None
        logging.info(f"Found containerId at top level: {container_id}")
        data = {"containerId": container_id}

    result_object = data.get("resultObject")

    if result_object:
        profiles = result_object.get("profiles")
        if profiles:
            logging.info("Agent completed successfully!")
            return result_object

    container_id = data.get("containerId")

    if container_id:
        logging.info(f"Container ID: {container_id}")
        logging.info(f"Polling for agent completion (max wait: {max_wait_time}s)...")
        logging.info("Press Ctrl+C to stop polling gracefully")

        start_time = time.time()
        interval = poll_interval

        while time.time() - start_time < max_wait_time:
            InterruptHandler.check_interrupt()

            try:
                time.sleep(interval)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, PROFILE_AGENT_ID)
                return container_id

            elapsed_time = int(time.time() - start_time)
            logging.info(f"Checking agent status... ({elapsed_time}s elapsed)")

            try:
                result = fetch_agent_output(PROFILE_AGENT_ID)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, PROFILE_AGENT_ID)
                return container_id

            if not result:
                interval = min(interval * 1.5, 60)
                continue

            status = None
            result_data = result.get("data", {})
            if result_data:
                status = result_data.get("status")
                current_container_id = result_data.get("containerId")

                if status == "success" and current_container_id == container_id:
                    logging.info("Agent completed successfully! Fetching result object...")
                    try:
                        container_result = fetch_container_result_object(container_id)
                        container_data = container_result.get("data", {})
                        result_object = container_data.get("resultObject", {})

                        profiles = result_object.get("profiles")
                        if profiles:
                            logging.info(f"Found {len(profiles)} profiles in result object")
                            return result_object
                    except Exception as e:
                        logging.warning(f"Could not fetch container result object: {e}")

            if status in ["error", "failure"]:
                logging.warning(f"Agent finished with status: {status}")
                error_msg = result_data.get("output", "Unknown error")
                logging.error(f"Error details: {error_msg}")
                break

            interval = min(interval * 1.5, 60)

    if InterruptHandler.is_interrupted():
        _log_container_instructions(container_id, PROFILE_AGENT_ID)
        return container_id

    logging.warning(f"Agent did not complete within {max_wait_time} seconds. Check PhantomBuster dashboard for results.")
    logging.info(f"Container ID: {container_id}")
    return None


@InterruptHandler.handle_interrupt
def scrape_activities_batch(profile_urls, max_wait_time=300, poll_interval=5):
    logging.info(f"Scraping activities for {len(profile_urls)} profiles in batch...")

    numberOfPosts = int(os.getenv("NUMBER_OF_POSTS", "10"))

    logging.info(f"Extracting activities: {numberOfPosts} posts per profile")

    argument = {"profileUrls": profile_urls, "numberOfPosts": numberOfPosts}
    session_cookie = os.getenv("LINKEDIN_SESSION_COOKIE")
    if session_cookie:
        argument["sessionCookie"] = session_cookie

    result = launch_agent(ACTIVITY_AGENT_ID, argument)

    if not result:
        logging.error("Error: No response from API")
        return None

    status = result.get("status")
    if status and status != "success":
        logging.error(f"Error: API returned status: {status}")
        error_msg = result.get("message") or result.get("error", "No error message")
        logging.error(f"Error message: {error_msg}")
        return None

    data = result.get("data", {})
    if not data:
        logging.warning("No data field in response, checking if containerId is at top level...")
        container_id = result.get("containerId")
        if not container_id:
            logging.error(f"Error: No data returned from API. Full response:\n{json.dumps(result, indent=2)}")
            return None
        logging.info(f"Found containerId at top level: {container_id}")
        data = {"containerId": container_id}

    result_object = data.get("resultObject")

    if result_object:
        profiles = result_object.get("profiles")
        if profiles:
            logging.info("Agent completed successfully!")
            return result_object

    container_id = data.get("containerId")

    if container_id:
        logging.info(f"Container ID: {container_id}")
        logging.info(f"Polling for agent completion (max wait: {max_wait_time}s)...")
        logging.info("Press Ctrl+C to stop polling gracefully")

        start_time = time.time()
        interval = poll_interval

        while time.time() - start_time < max_wait_time:
            InterruptHandler.check_interrupt()

            try:
                time.sleep(interval)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, ACTIVITY_AGENT_ID)
                return container_id

            elapsed_time = int(time.time() - start_time)
            logging.info(f"Checking agent status... ({elapsed_time}s elapsed)")

            try:
                result = fetch_agent_output(ACTIVITY_AGENT_ID)
            except KeyboardInterrupt:
                InterruptHandler.set_interrupted()
                _log_container_instructions(container_id, ACTIVITY_AGENT_ID)
                return container_id

            if not result:
                interval = min(interval * 1.5, 60)
                continue

            status = None
            result_data = result.get("data", {})
            if result_data:
                status = result_data.get("status")
                current_container_id = result_data.get("containerId")

                if status == "success" and current_container_id == container_id:
                    logging.info("Agent completed successfully! Fetching result object...")
                    try:
                        container_result = fetch_container_result_object(container_id)
                        container_data = container_result.get("data", {})
                        result_object = container_data.get("resultObject", {})

                        profiles = result_object.get("profiles")
                        if profiles:
                            logging.info(f"Found {len(profiles)} profiles in result object")
                            return result_object
                    except Exception as e:
                        logging.warning(f"Could not fetch container result object: {e}")

            if status in ["error", "failure"]:
                logging.warning(f"Agent finished with status: {status}")
                error_msg = result_data.get("output", "Unknown error")
                logging.error(f"Error details: {error_msg}")
                break

            interval = min(interval * 1.5, 60)

    if InterruptHandler.is_interrupted():
        _log_container_instructions(container_id, ACTIVITY_AGENT_ID)
        return container_id

    logging.warning(f"Agent did not complete within {max_wait_time} seconds. Check PhantomBuster dashboard for results.")
    logging.info(f"Container ID: {container_id}")
    return None


def generate_message_with_ollama(prompt):
    url = f"{OLLAMA_BASE_URL}/api/generate"

    response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
    if response.status_code != 200:
        model_to_use = OLLAMA_MODEL
        payload = {"model": model_to_use, "prompt": prompt, "stream": False, "options": {"temperature": 0.1, "num_predict": 300}}

        timeout = int(os.getenv("OLLAMA_TIMEOUT", "300"))
        logging.debug(f"Calling Ollama with timeout: {timeout}s")
        response = requests.post(url, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json()
        logging.debug(f"Ollama generate response:\n{json.dumps(result, indent=2)}")
        return result.get("response", "").strip()

    models_data = response.json()
    logging.debug(f"Ollama tags response:\n{json.dumps(models_data, indent=2)}")
    available_models = [m.get("name", "") for m in models_data.get("models", [])]

    model_to_use = OLLAMA_MODEL
    if model_to_use not in available_models:
        if not available_models:
            logging.error("Error: No models available in Ollama. Please install a model first.")
            return None
        model_to_use = available_models[0]
        logging.warning(f'Warning: Model "{OLLAMA_MODEL}" not found. Using "{model_to_use}" instead.')

    payload = {"model": model_to_use, "prompt": prompt, "stream": False, "options": {"temperature": 0.1, "num_predict": 300}}

    timeout = int(os.getenv("OLLAMA_TIMEOUT", "300"))
    logging.debug(f"Calling Ollama with timeout: {timeout}s")
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    result = response.json()
    logging.debug(f"Ollama generate response:\n{json.dumps(result, indent=2)}")
    return result.get("response", "").strip()


def generate_message_for_profile(profile_data):
    name = profile_data.get("firstName") or profile_data.get("fullName") or "there"
    title = profile_data.get("headline") or profile_data.get("jobTitle") or ""
    company = profile_data.get("company") or ""

    experience_text = ""
    if profile_data.get("jobTitle") and profile_data.get("company"):
        experience_text = f"{profile_data.get('jobTitle')} at {profile_data.get('company')}"

    if not experience_text and profile_data.get("positions"):
        positions = profile_data.get("positions")
        if isinstance(positions, list) and len(positions) > 0:
            recent_experience = positions[0] if isinstance(positions[0], dict) else {}
            if isinstance(recent_experience, dict):
                experience_text = f"{recent_experience.get('title', '')} at {recent_experience.get('companyName', '')}"

    recent_posts = "No recent posts"
    if profile_data.get("posts"):
        posts = profile_data.get("posts")
        if isinstance(posts, list):
            post_texts = []
            for post in posts[:3]:
                if isinstance(post, dict):
                    post_text = post.get("text", "") or post.get("content", "")
                    if post_text:
                        post_texts.append(post_text[:200])
                if isinstance(post, str):
                    post_texts.append(post[:200])
            if post_texts:
                recent_posts = " | ".join(post_texts)

    if profile_data.get("articles"):
        articles = profile_data.get("articles")
        if isinstance(articles, list):
            article_texts = []
            for article in articles[:2]:
                if isinstance(article, dict):
                    article_text = article.get("title", "") or article.get("text", "")
                    if article_text:
                        article_texts.append(article_text[:200])
                if isinstance(article, str):
                    article_texts.append(article[:200])
            if article_texts:
                recent_posts = (
                    (recent_posts + " | Articles: " + " | ".join(article_texts))
                    if recent_posts != "No recent posts"
                    else "Articles: " + " | ".join(article_texts)
                )

    prompt_file = Path(__file__).parent / "prompt.txt"
    if not prompt_file.exists():
        logging.error(f"Error: prompt.txt not found at {prompt_file}")
        return None

    with open(prompt_file, "r", encoding="utf-8") as f:
        prompt_template = f.read()

    prompt = prompt_template.format(name=name, title=title, company=company, experience_text=experience_text, recent_posts=recent_posts)

    return generate_message_with_ollama(prompt)


def run_search_step(search_url, output_file=None, rerun=False):
    try:
        output_dir = get_output_directory("1-search")
        if not output_file:
            output_file = get_output_filename(output_dir, "output")
        if output_file and not isinstance(output_file, Path):
            output_file = output_dir / Path(output_file).name

        if not rerun:
            logging.info("Retrieving results from last successful search execution...")
            container_id = get_last_successful_container(SEARCH_AGENT_ID)
            if container_id:
                logging.info(f"Found last successful search container: {container_id}")
                export_result = export_agent_to_json(SEARCH_AGENT_ID, container_id, str(output_file))
                if export_result and output_file.exists() and output_file.stat().st_size > 0:
                    profiles = load_prospects_json(str(output_file))
                    if profiles:
                        logging.info(f"Successfully retrieved {len(profiles)} prospects from last execution")
                        logging.info(f"Results saved to: {output_file}")
                        return str(output_file)
                    logging.warning("Exported file is empty or invalid")
                logging.warning("Failed to export results from container, will launch new search")
            logging.info("No successful search containers found, launching new search...")

        if not search_url:
            logging.error("Error: Missing required environment variable: LINKEDIN_SEARCH_URL")
            return False

        logging.info("Launching new search...")
        result = search_prospects(search_url)
        if not result:
            if InterruptHandler.is_interrupted():
                logging.info("Search step interrupted by user")
                if isinstance(result, str):
                    container_id = result
                    container_id_file = output_dir / "container_id.txt"
                    try:
                        with open(container_id_file, "w") as f:
                            f.write(container_id)
                        logging.info(f"Container ID saved to: {container_id_file}")
                        logging.info("You can fetch results later using:")
                        logging.info(f"  uv run python app.py export --container-id {container_id}")
                        logging.info(f"  make export AGENT_ID={SEARCH_AGENT_ID} CONTAINER_ID={container_id}")
                    except Exception as e:
                        logging.warning(f"Could not save container ID: {e}")
                return False
            logging.error("Failed to get prospect list")
            return False

        if isinstance(result, str):
            container_id = result
            container_id_file = output_dir / "container_id.txt"
            try:
                with open(container_id_file, "w") as f:
                    f.write(container_id)
                logging.info(f"Container ID saved to: {container_id_file}")
            except Exception as e:
                logging.warning(f"Could not save container ID: {e}")
            logging.info(f"Search was interrupted. Container ID: {container_id}")
            logging.info("You can fetch results later using:")
            logging.info(f"  uv run python app.py export --container-id {container_id}")
            logging.info(f"  make export AGENT_ID={SEARCH_AGENT_ID} CONTAINER_ID={container_id}")
            return False

        profiles = None
        if isinstance(result, dict):
            result_object = result
            profiles = result_object.get("profiles", [])
            if not profiles and isinstance(result_object, list):
                profiles = result_object

        if not profiles:
            logging.error("No profiles found in results")
            return False

        logging.info(f"Found {len(profiles)} prospects")

        organized_profiles = [normalize_and_organize_profile(p) for p in profiles]

        with open(output_file, "w") as f:
            json.dump(organized_profiles, f, indent=2, ensure_ascii=False)

        logging.info(f"\nSaved {len(profiles)} prospects to {output_file}")
        return str(output_file)
    except KeyboardInterrupt:
        logging.warning("\nSearch step interrupted by user")
        if InterruptHandler.is_interrupted():
            logging.info("Finishing current operations...")
        return False
    except Exception as e:
        logging.error(f"Error in search step: {type(e).__name__}: {str(e)}")
        logging.error("Stack trace:")
        logging.error("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        raise


def run_profile_step(input_file=None, output_file=None, is_second_pass=False):
    try:
        output_dir = get_output_directory("2-profile")
        if not output_file:
            output_file = get_output_filename(output_dir, "output")
        if output_file and not isinstance(output_file, Path):
            output_file = output_dir / Path(output_file).name

        if not input_file:
            search_dir = get_output_directory("1-search")
            if not search_dir.exists():
                logging.error(f"Error: Search directory not found: {search_dir}")
                logging.error("Please run the search step first or provide a valid prospects file.")
                return False
            json_files = list(search_dir.glob("output_*.json"))
            if json_files:
                input_file = max(json_files, key=lambda p: p.stat().st_mtime)
                logging.info(f"Using latest search output file: {input_file}")

            if not json_files:
                all_json_files = list(search_dir.glob("*.json"))
                if all_json_files:
                    input_file = max(all_json_files, key=lambda p: p.stat().st_mtime)
                    logging.info(f"Using latest JSON file: {input_file}")

                if not all_json_files:
                    container_id = None
                    container_id_file = search_dir / "container_id.txt"
                    if container_id_file.exists():
                        try:
                            with open(container_id_file, "r") as f:
                                container_id = f.read().strip()
                            logging.info(f"Found saved container ID from interrupted search: {container_id}")
                            logging.info("Checking if container has completed...")
                            try:
                                container_result = fetch_container_result_object(container_id)
                                container_data = container_result.get("data", {})
                                result_object = container_data.get("resultObject", {})
                                profiles = result_object.get("profiles", [])
                                if profiles:
                                    logging.info(f"Container {container_id} has completed with {len(profiles)} profiles")
                                    export_output = search_dir / "exported_from_container.json"
                                    export_result = export_agent_to_json(SEARCH_AGENT_ID, container_id, str(export_output))
                                    if export_result and export_output.exists() and export_output.stat().st_size > 0:
                                        logging.info(f"Successfully exported results to {export_output}")
                                        input_file = export_output
                                    else:
                                        logging.warning("Failed to export results from container, will try to fetch from API")
                                        container_id = None
                                else:
                                    logging.info(f"Container {container_id} exists but result object is not ready yet")
                                    container_id = None
                            except Exception as e:
                                logging.debug(f"Container {container_id} may still be running or not ready: {e}")
                                container_id = None
                        except Exception as e:
                            logging.debug(f"Could not read container_id.txt: {e}")

                    if not container_id:
                        logging.info("No saved container ID found. Fetching from last successful search container...")
                        container_id = get_last_successful_container(SEARCH_AGENT_ID, wait_for_running=True)

                    if not container_id:
                        logging.error("No successful search containers found")
                        logging.error("Please run the search step first or provide a valid prospects file.")
                        logging.info("")
                        logging.info("You can specify an input file manually:")
                        logging.info("  make profile INPUT=/path/to/prospects.json")
                        logging.info("  uv run python app.py profile --input /path/to/prospects.json")
                        return False

                    logging.info(f"Found last successful search container: {container_id}")
                    export_output = search_dir / "exported_from_container.json"
                    export_result = export_agent_to_json(SEARCH_AGENT_ID, container_id, str(export_output))
                    if not export_result or not export_output.exists() or export_output.stat().st_size == 0:
                        logging.error("Failed to export results from container")
                        return False

                    logging.info(f"Successfully exported results to {export_output}")
                    input_file = export_output

        input_file = Path(input_file)
        if not input_file.exists():
            logging.error(f"Error: Input file not found: {input_file}")
            logging.error("Please run the search step first or provide a valid prospects file.")
            return False

        logging.info(f"Loading prospects from: {input_file}")

        input_file_str = str(input_file)
        if not input_file_str.endswith(".json"):
            logging.error("Error: Profile step requires a JSON file as input")
            return False

        profiles = load_prospects_json(input_file_str)

        if not profiles:
            logging.error("Error: No data found in input file")
            return False

        max_prospects = int(os.getenv("MAX_PROSPECTS", "10"))
        logging.info(f"Processing up to {max_prospects} prospects")

        profile_urls = []
        profile_map = {}

        for profile in profiles[:max_prospects]:
            profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
            if profile_url:
                profile_urls.append(profile_url)
                profile_map[profile_url] = profile

        if not profile_urls:
            logging.warning("No valid profile URLs found")
            return False

        logging.info(f"Found {len(profile_urls)} valid profile URLs")
        logging.info("Launching batch profile scraping...")

        result_data = scrape_profiles_batch(profile_urls)

        if not result_data:
            if InterruptHandler.is_interrupted():
                logging.warning("Profile scraping was interrupted")
                return False
            logging.error("Failed to scrape profiles")
            return False

        if isinstance(result_data, str):
            container_id = result_data
            logging.warning(f"Profile scraping was interrupted. Container ID: {container_id}")
            logging.info("You can fetch results later using:")
            logging.info(f"  uv run python app.py export --container-id {container_id} --agent-id {PROFILE_AGENT_ID}")
            return False

        enriched_profiles = profiles.copy()

        profiles_list = None
        if isinstance(result_data, dict):
            profiles_list = result_data.get("profiles", [])
            if not profiles_list and result_data:
                profiles_list = [result_data]
        if isinstance(result_data, list):
            profiles_list = result_data

        if profiles_list:
            for profile_data in profiles_list:
                profile_url = profile_data.get("profileUrl") or profile_data.get("url")
                if not profile_url:
                    continue
                for i, profile in enumerate(enriched_profiles):
                    if (profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")) == profile_url:
                        enriched_profiles[i].update(profile_data)
                        break

        organized_profiles = [normalize_and_organize_profile(p) for p in enriched_profiles]

        with open(output_file, "w") as f:
            json.dump(organized_profiles, f, indent=2, ensure_ascii=False)

        logging.info(f"\nSaved enriched data to {output_file}")
        logging.info(f"Total profiles: {len(organized_profiles)}")

        if not is_second_pass:
            logging.info(f"\nRunning profile step again with {output_file}...")
            return run_profile_step(str(output_file), str(output_file), is_second_pass=True)

        return str(output_file)
    except Exception as e:
        logging.error(f"Error in profile step: {type(e).__name__}: {str(e)}")
        logging.error("Stack trace:")
        logging.error("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        raise


def run_activity_step(input_file=None, output_file=None):
    try:
        output_dir = get_output_directory("3-activity")
        if not output_file:
            output_file = get_output_filename(output_dir, "output")
        if output_file and not isinstance(output_file, Path):
            output_file = output_dir / Path(output_file).name

        if not input_file:
            profile_dir = get_output_directory("2-profile")
            if not profile_dir.exists():
                logging.error(f"Error: Profile directory not found: {profile_dir}")
                logging.error("Please run the profile step first or provide a valid prospects file.")
                return False
            json_files = list(profile_dir.glob("output_*.json"))
            if json_files:
                input_file = max(json_files, key=lambda p: p.stat().st_mtime)
                logging.info(f"Using latest profile output file: {input_file}")

            if not json_files:
                all_json_files = list(profile_dir.glob("*.json"))
                if all_json_files:
                    input_file = max(all_json_files, key=lambda p: p.stat().st_mtime)
                    logging.info(f"Using latest JSON file: {input_file}")

                if not all_json_files:
                    logging.info("No JSON files found in profile directory. Fetching from last successful search container...")
                    container_id = get_last_successful_container(SEARCH_AGENT_ID, wait_for_running=True)
                    if not container_id:
                        logging.error("No successful search containers found")
                        logging.error("Please run the search step first or provide a valid prospects file.")
                        return False

                    logging.info(f"Found last successful search container: {container_id}")
                    export_output = profile_dir / "exported_from_search_container.json"
                    export_result = export_agent_to_json(SEARCH_AGENT_ID, container_id, str(export_output))
                    if not export_result or not export_output.exists() or export_output.stat().st_size == 0:
                        logging.error("Failed to export results from container")
                        return False

                    logging.info(f"Successfully exported results to {export_output}")
                    input_file = export_output

        input_file = Path(input_file)
        if not input_file.exists():
            logging.error(f"Error: Input file not found: {input_file}")
            logging.error("Please run the profile step first or provide a valid prospects file.")
            return False

        logging.info(f"Loading prospects from: {input_file}")

        input_file_str = str(input_file)
        if not input_file_str.endswith(".json"):
            logging.error("Error: Activity step requires a JSON file as input")
            return False

        profiles = load_prospects_json(input_file_str)

        if not profiles:
            logging.error("Error: No data found in input file")
            return False

        max_prospects = int(os.getenv("MAX_PROSPECTS", "10"))
        logging.info(f"Processing up to {max_prospects} prospects")

        profile_urls = []
        profile_map = {}

        for profile in profiles[:max_prospects]:
            profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
            if profile_url:
                profile_urls.append(profile_url)
                profile_map[profile_url] = profile

        if not profile_urls:
            logging.warning("No valid profile URLs found")
            return False

        logging.info(f"Found {len(profile_urls)} valid profile URLs")
        logging.info("Launching batch activity extraction...")

        result_data = scrape_activities_batch(profile_urls)

        if not result_data:
            if InterruptHandler.is_interrupted():
                logging.warning("Activity scraping was interrupted")
                return False
            logging.error("Failed to scrape activities")
            return False

        if isinstance(result_data, str):
            container_id = result_data
            logging.warning(f"Activity scraping was interrupted. Container ID: {container_id}")
            logging.info("You can fetch results later using:")
            logging.info(f"  uv run python app.py export --container-id {container_id} --agent-id {ACTIVITY_AGENT_ID}")
            return False

        enriched_profiles = profiles.copy()

        activities_list = None
        if isinstance(result_data, dict):
            activities_list = result_data.get("profiles", [])
            if not activities_list and result_data:
                activities_list = [result_data]
        if isinstance(result_data, list):
            activities_list = result_data

        if activities_list:
            for activity_data in activities_list:
                profile_url = activity_data.get("profileUrl") or activity_data.get("url")
                if not profile_url:
                    continue
                for i, profile in enumerate(enriched_profiles):
                    if (profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")) == profile_url:
                        enriched_profiles[i].update(activity_data)
                        break

        organized_profiles = [normalize_and_organize_profile(p) for p in enriched_profiles]

        with open(output_file, "w") as f:
            json.dump(organized_profiles, f, indent=2, ensure_ascii=False)

        logging.info(f"\nSaved enriched data with activity to {output_file}")
        logging.info(f"Total profiles: {len(organized_profiles)}")
        return str(output_file)
    except Exception as e:
        logging.error(f"Error in activity step: {type(e).__name__}: {str(e)}")
        logging.error("Stack trace:")
        logging.error("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        raise


def run_message_generation_step(input_file=None, output_file=None, send_messages=False):
    try:
        output_dir = get_output_directory("4-messages")
        if not output_file:
            output_file = get_output_filename(output_dir, "output")
        if output_file and not isinstance(output_file, Path):
            output_file = output_dir / Path(output_file).name

        if not input_file:
            activity_dir = get_output_directory("3-activity")
            if not activity_dir.exists():
                logging.error(f"Error: Activity directory not found: {activity_dir}")
                logging.error("Please run the activity step first or provide a valid prospects file.")
                return False
            json_files = list(activity_dir.glob("output_*.json"))
            if json_files:
                input_file = max(json_files, key=lambda p: p.stat().st_mtime)
                logging.info(f"Using latest activity output file: {input_file}")

            if not json_files:
                all_json_files = list(activity_dir.glob("*.json"))
                if all_json_files:
                    input_file = max(all_json_files, key=lambda p: p.stat().st_mtime)
                    logging.info(f"Using latest JSON file: {input_file}")

                if not all_json_files:
                    logging.info("No JSON files found in activity directory. Fetching from last successful profile container...")
                    container_id = get_last_successful_container(PROFILE_AGENT_ID, wait_for_running=True)
                    if not container_id:
                        logging.error("No successful profile containers found")
                        logging.error("Please run the profile step first or provide a valid prospects file.")
                        return False

                    logging.info(f"Found last successful profile container: {container_id}")
                    export_output = activity_dir / "exported_from_profile_container.json"
                    export_result = export_agent_to_json(PROFILE_AGENT_ID, container_id, str(export_output))
                    if not export_result or not export_output.exists() or export_output.stat().st_size == 0:
                        logging.error("Failed to export results from container")
                        return False

                    logging.info(f"Successfully exported results to {export_output}")
                    input_file = export_output

        input_file = Path(input_file)
        if not input_file.exists():
            logging.error(f"Error: Input file not found: {input_file}")
            logging.error("Please run the activity step first or provide a valid prospects file.")
            return False

        logging.info(f"Loading prospects from: {input_file}")

        input_file_str = str(input_file)
        if not input_file_str.endswith(".json"):
            logging.error("Error: Message generation step requires a JSON file as input")
            return False

        profiles = load_prospects_json(input_file_str)

        if not profiles:
            logging.error("Error: No data found in input file")
            return False
        max_prospects = int(os.getenv("MAX_PROSPECTS", "10"))
        logging.info(f"Generating personalized messages for up to {max_prospects} prospects...")

        profiles_with_messages = []
        for i, profile in enumerate(profiles[:max_prospects], 1):
            profile_url = profile.get("profileUrl") or profile.get("url") or profile.get("linkedInUrl")
            name = profile.get("firstName") or profile.get("fullName") or "Unknown"

            logging.info(f"[{i}/{min(max_prospects, len(profiles))}] Generating message for {name}...")

            message = generate_message_for_profile(profile)

            if message:
                profile["personalizedMessage"] = message
                logging.debug(f"  Generated message: {message[:80]}...")
            if not message:
                profile["personalizedMessage"] = None
                logging.warning(f"  Failed to generate message")

            profiles_with_messages.append(profile)

        organized_profiles = [normalize_and_organize_profile(p) for p in profiles_with_messages]

        with open(output_file, "w") as f:
            json.dump(organized_profiles, f, indent=2, ensure_ascii=False)

        logging.info(f"\nSaved prospects with personalized messages to {output_file}")
        logging.info(f"Total rows: {len(organized_profiles)}")

        if send_messages:
            if not OUTREACH_AGENT_ID:
                logging.error("\nError: OUTREACH_AGENT_ID not configured. Cannot send messages.")
                logging.error("Set OUTREACH_AGENT_ID in your .env file to enable sending.")
                return str(output_file)
            logging.info("\nSending connection requests with personalized messages...")
            send_outreach_batch(organized_profiles)
            return str(output_file)

        logging.info("\nMessages generated but not sent. Use --send flag to send connection requests.")
        if OUTREACH_AGENT_ID:
            logging.info(f"To send messages, run: uv run python app.py messages --send --input {output_file}")
        if not OUTREACH_AGENT_ID:
            logging.warning("Note: OUTREACH_AGENT_ID not configured. Set it in your .env file to enable sending.")

        return str(output_file)
    except Exception as e:
        logging.error(f"Error in message generation step: {type(e).__name__}: {str(e)}")
        logging.error("Stack trace:")
        logging.error("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        raise


def send_outreach_batch(profiles_with_messages):
    if not OUTREACH_AGENT_ID:
        logging.error("Error: Missing required environment variable: OUTREACH_AGENT_ID")
        return False

    profiles_to_send = []
    for prospect in profiles_with_messages:
        profile_url = prospect.get("profileUrl") or prospect.get("url") or prospect.get("linkedInUrl")
        message = prospect.get("personalizedMessage") or prospect.get("message")
        if profile_url and message:
            profiles_to_send.append({"profileUrl": profile_url, "message": message})

    if not profiles_to_send:
        logging.warning("No prospects with valid messages to send")
        return False

    logging.info(f"Preparing to send {len(profiles_to_send)} connection requests...")

    profile_urls = [p["profileUrl"] for p in profiles_to_send]
    messages = [p["message"] for p in profiles_to_send]

    numberOfProfilesPerLaunch = int(os.getenv("NUMBER_OF_PROFILES_PER_LAUNCH", "50"))
    argument = {
        "profileUrls": profile_urls,
        "messages": messages,
        "numberOfProfilesPerLaunch": numberOfProfilesPerLaunch,
    }
    session_cookie = os.getenv("LINKEDIN_SESSION_COOKIE")
    if session_cookie:
        argument["sessionCookie"] = session_cookie

    result = launch_agent(OUTREACH_AGENT_ID, argument)

    if result.get("status") != "success":
        logging.error(f'\nError launching outreach campaign: {result.get("error", "Unknown error")}')
        return False

    data = result.get("data", {})
    container_id = data.get("containerId")
    logging.info(f"\nOutreach campaign launched successfully!")
    if container_id:
        logging.info(f"Container ID: {container_id}")
    logging.info("Check the PhantomBuster dashboard to monitor the campaign progress.")
    return True


def validate_environment(step, agent_id=None):
    errors = []

    if step in ["search", "profile", "activity", "all", "export"]:
        if not PHANTOMBUSTER_API_KEY:
            errors.append("PHANTOMBUSTER_API_KEY")
        if not os.getenv("LINKEDIN_SESSION_COOKIE"):
            errors.append("LINKEDIN_SESSION_COOKIE")

    if step in ["search", "all"]:
        if not SEARCH_AGENT_ID:
            errors.append("SEARCH_AGENT_ID")
        if not os.getenv("LINKEDIN_SEARCH_URL"):
            errors.append("LINKEDIN_SEARCH_URL")

    if step in ["profile", "all"]:
        if not PROFILE_AGENT_ID:
            errors.append("PROFILE_AGENT_ID")

    if step in ["activity", "all"]:
        if not ACTIVITY_AGENT_ID:
            errors.append("ACTIVITY_AGENT_ID")

    if step in ["messages", "all"]:
        if not OLLAMA_BASE_URL:
            errors.append("OLLAMA_BASE_URL")

    if step == "export":
        if not agent_id and not SEARCH_AGENT_ID:
            errors.append("SEARCH_AGENT_ID or --agent-id")

    if errors:
        logging.error("Error: Missing required environment variables:")
        for error in errors:
            logging.error(f"  - {error}")
        return False

    return True


def main():
    parser = argparse.ArgumentParser(description="LinkedIn prospect automation script")
    parser.add_argument(
        "step",
        choices=["search", "profile", "activity", "messages", "all", "export"],
        help="Which step to execute: search (find prospects), profile (scrape profiles), activity (extract activities), messages (generate personalized messages), all (all steps), or export (fetch completed agent results)",
    )
    parser.add_argument("--input", help="Input file for profile/activity step (defaults to previous step output in timestamped folder)")
    parser.add_argument(
        "--output",
        help="Output filename (defaults to output.json in timestamped step folder: ddmmyyyy/step1-search/, step2-profile/, step3-activity/)",
    )
    parser.add_argument("--agent-id", help="Agent ID for export step (default: SEARCH_AGENT_ID from env)")
    parser.add_argument("--container-id", help="Container ID for export step (optional, if provided will use container instead of agent)")
    parser.add_argument("--send", action="store_true", help="Send connection requests after generating messages (messages step only)")
    parser.add_argument(
        "--rerun", action="store_true", help="Force a new search execution instead of retrieving last successful result (search step only)"
    )

    args = parser.parse_args()

    try:
        if not validate_environment(args.step, args.agent_id):
            sys.exit(1)

        if args.step == "search":
            search_url = os.getenv("LINKEDIN_SEARCH_URL")
            output_file = args.output
            rerun = args.rerun
            result = run_search_step(search_url, output_file, rerun=rerun)
            if not result:
                if InterruptHandler.is_interrupted():
                    logging.info("Search step interrupted. Container ID has been saved for later retrieval.")
                    sys.exit(0)
                logging.error("Search step failed")
                sys.exit(1)
            logging.info(f"Search step completed. Output saved to: {result}")
            return

        if args.step == "profile":
            input_file = args.input
            output_file = args.output
            result = run_profile_step(input_file, output_file)
            if not result:
                logging.error("Profile step failed")
                sys.exit(1)
            logging.info(f"Profile step completed. Output saved to: {result}")
            return

        if args.step == "activity":
            input_file = args.input
            output_file = args.output
            result = run_activity_step(input_file, output_file)
            if not result:
                logging.error("Activity step failed")
                sys.exit(1)
            logging.info(f"Activity step completed. Output saved to: {result}")
            return

        if args.step == "messages":
            input_file = args.input
            output_file = args.output
            result = run_message_generation_step(input_file, output_file, send_messages=args.send)
            if not result:
                logging.error("Message generation step failed")
                sys.exit(1)
            logging.info(f"Message generation step completed. Output saved to: {result}")
            return

        if args.step == "all":
            search_url = os.getenv("LINKEDIN_SEARCH_URL")
            rerun = args.rerun
            search_result = run_search_step(search_url, rerun=rerun)
            if not search_result:
                logging.error("Search step failed, stopping workflow")
                sys.exit(1)

            profile_result = run_profile_step()
            if not profile_result:
                logging.error("Profile step failed, stopping workflow")
                sys.exit(1)

            activity_result = run_activity_step()
            if not activity_result:
                logging.error("Activity step failed, stopping workflow")
                sys.exit(1)

            messages_result = run_message_generation_step(send_messages=args.send)
            if not messages_result:
                logging.error("Message generation step failed, stopping workflow")
                sys.exit(1)

            logging.info(f"\nAll steps completed successfully!")
            logging.info(f"Search output: {search_result}")
            logging.info(f"Profile output: {profile_result}")
            logging.info(f"Activity output: {activity_result}")
            logging.info(f"Messages output: {messages_result}")
            return

        if args.step == "export":
            output_file = args.output or "prospects.json"

            agent_id = args.agent_id or SEARCH_AGENT_ID
            container_id = args.container_id

            if not agent_id:
                logging.error("Error: Agent ID required. Provide --agent-id or set SEARCH_AGENT_ID in environment.")
                sys.exit(1)

            result = export_agent_to_json(agent_id, container_id, output_file)
            if not result:
                logging.error("Export step failed")
                sys.exit(1)
            return

    except KeyboardInterrupt:
        logging.warning("\nOperation interrupted by user")
        if InterruptHandler.is_interrupted():
            logging.info("Finishing current operations and cleaning up...")
        logging.info("Exiting gracefully...")
        sys.exit(0)
    except Exception as e:
        logging.error(f"\n{'=' * 80}")
        logging.error(f"FATAL ERROR: {type(e).__name__}: {str(e)}")
        logging.error(f"{'=' * 80}")
        logging.error("Full stack trace:")
        logging.error("".join(traceback.format_exception(type(e), e, e.__traceback__)))
        logging.error(f"{'=' * 80}")
        sys.exit(1)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    main()
